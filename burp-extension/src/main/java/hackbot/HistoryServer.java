package hackbot;

import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.UncheckedIOException;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.BooleanSupplier;
import java.util.function.Consumer;

import static java.nio.charset.StandardCharsets.ISO_8859_1;
import static java.nio.charset.StandardCharsets.UTF_8;

/**
 * Serves the proxy history over HTTP, to programs on this computer only.
 *
 * <p>Hand-written because Burp's own Java runtime has no jdk.httpserver module.
 * It knows three GET requests and nothing that changes Burp:
 *
 * <pre>
 * /status              who is answering; needs no consent
 * /index               one line per history item: id, time, URL, kind of response
 * /items?ids=1-50,72   the items in full, one per line, messages in base64
 * </pre>
 *
 * Lists are sent as one JSON object per line, in chunks: a connection that
 * breaks half way is an error for the reader, never a shorter history.
 */
final class HistoryServer implements AutoCloseable {
    static final int API_VERSION = 2;
    /** A longer message is cut and marked: one download must not fill the memory. */
    static final int MAX_MESSAGE = 20 * 1024 * 1024;

    private static final int MAX_HEAD = 64 * 1024;
    private static final int MAX_IDS = 10_000;
    private static final int READ_TIMEOUT_MS = 10_000;

    private final ServerSocket socket;
    private final History history;
    private final BooleanSupplier consent;
    private final Consumer<String> log;
    private final ExecutorService connections = Executors.newVirtualThreadPerTaskExecutor();

    /** Port 0 picks a free one. */
    HistoryServer(int port, History history, BooleanSupplier consent, Consumer<String> log)
            throws IOException {
        this.socket = new ServerSocket(port, 50, InetAddress.getByAddress(new byte[] {127, 0, 0, 1}));
        this.history = history;
        this.consent = consent;
        this.log = log;
        Thread.ofPlatform().daemon().name("hackbot-bridge").start(this::accept);
    }

    int port() {
        return socket.getLocalPort();
    }

    @Override
    public void close() throws IOException {
        socket.close();
        connections.shutdownNow();
    }

    private void accept() {
        while (!socket.isClosed()) {
            try {
                Socket client = socket.accept();
                connections.execute(() -> serve(client));
            } catch (IOException | RuntimeException error) {
                if (!socket.isClosed()) {
                    log.accept("Could not accept a connection: " + error);
                }
            }
        }
    }

    private void serve(Socket client) {
        try (client;
             InputStream in = new BufferedInputStream(client.getInputStream());
             OutputStream out = new BufferedOutputStream(client.getOutputStream(), 64 * 1024)) {
            client.setSoTimeout(READ_TIMEOUT_MS);
            answer(in, out);
            out.flush();
        } catch (IOException | UncheckedIOException error) {
            // The reader went away; it knows, and there is nobody left to tell.
        } catch (RuntimeException error) {
            log.accept("Reading the proxy history failed: " + error);
        }
    }

    private void answer(InputStream in, OutputStream out) throws IOException {
        String head = readHead(in);
        if (head == null) {
            refuse(out, "400 Bad Request", "Malformed request");
            return;
        }
        String[] lines = head.split("\r\n", -1);
        String[] start = lines[0].split(" ");
        Map<String, String> headers = new HashMap<>();
        for (int i = 1; i < lines.length; i++) {
            int colon = lines[i].indexOf(':');
            if (colon > 0) {
                headers.put(lines[i].substring(0, colon).trim().toLowerCase(Locale.ROOT),
                        lines[i].substring(colon + 1).trim());
            }
        }
        if (start.length != 3 || !start[0].equals("GET")) {
            refuse(out, "405 Method Not Allowed", "Only GET is supported");
            return;
        }
        // Keeps out the web pages open in a browser on this computer. They can
        // send requests here, but not under a local name (DNS rebinding), nor
        // with a header of their own without asking first, which is refused.
        if (!isLocal(headers.get("host")) || headers.containsKey("origin")
                || !headers.containsKey("x-hackbot")) {
            refuse(out, "400 Bad Request", "Only HackBot may read from here");
            return;
        }

        String[] target = start[1].split("\\?", 2);
        switch (target[0]) {
            case "/status" -> send(out, "200 OK",
                    "{\"name\":\"hackbot-bridge\",\"api\":" + API_VERSION + "}");
            case "/index" -> {
                if (allowed(out)) {
                    stream(out, line -> history.entries(entry -> line.accept(json(entry))));
                }
            }
            case "/items" -> {
                Set<Integer> ids = parseIds(target.length > 1 ? target[1] : "");
                if (ids == null) {
                    refuse(out, "400 Bad Request", "Expected ids, such as ids=1-50,72");
                } else if (allowed(out)) {
                    stream(out, line -> history.items(ids, item -> line.accept(json(item))));
                }
            }
            default -> refuse(out, "404 Not Found", "Unknown path");
        }
    }

    private boolean allowed(OutputStream out) throws IOException {
        if (consent.getAsBoolean()) {
            return true;
        }
        refuse(out, "403 Forbidden", "Denied in Burp");
        return false;
    }

    private static String readHead(InputStream in) throws IOException {
        ByteArrayOutputStream head = new ByteArrayOutputStream();
        int matched = 0;
        while (head.size() < MAX_HEAD) {
            int next = in.read();
            if (next < 0) {
                return null;
            }
            head.write(next);
            matched = next == "\r\n\r\n".charAt(matched) ? matched + 1 : next == '\r' ? 1 : 0;
            if (matched == 4) {
                return head.toString(ISO_8859_1);
            }
        }
        return null;
    }

    private static boolean isLocal(String host) {
        if (host == null) {
            return false;
        }
        String name = host.replaceFirst(":\\d+$", "");
        return name.equals("localhost") || name.equals("127.0.0.1");
    }

    /** "ids=1-3,7" is 1, 2, 3 and 7. Null when malformed or too many. */
    static Set<Integer> parseIds(String query) {
        if (!query.matches("ids=\\d{1,9}(-\\d{1,9})?(,\\d{1,9}(-\\d{1,9})?)*")) {
            return null;
        }
        Set<Integer> ids = new HashSet<>();
        for (String part : query.substring(4).split(",")) {
            String[] ends = part.split("-");
            int first = Integer.parseInt(ends[0]);
            int last = Integer.parseInt(ends[ends.length - 1]);
            if (last < first || (long) last - first + ids.size() >= MAX_IDS) {
                return null;
            }
            for (int id = first; id <= last; id++) {
                ids.add(id);
            }
        }
        return ids;
    }

    private static void refuse(OutputStream out, String status, String why) throws IOException {
        send(out, status, "{\"error\":" + quote(why) + "}");
    }

    private static void send(OutputStream out, String status, String json) throws IOException {
        byte[] body = json.getBytes(UTF_8);
        out.write(("HTTP/1.1 " + status + "\r\nContent-Type: application/json\r\nContent-Length: "
                + body.length + "\r\nConnection: close\r\n\r\n").getBytes(ISO_8859_1));
        out.write(body);
    }

    /** If the producer fails, the closing chunk is never written: see the class comment. */
    private static void stream(OutputStream out, Consumer<Consumer<String>> producer)
            throws IOException {
        out.write(("HTTP/1.1 200 OK\r\nContent-Type: application/x-ndjson\r\n"
                + "Transfer-Encoding: chunked\r\nConnection: close\r\n\r\n").getBytes(ISO_8859_1));
        producer.accept(line -> {
            byte[] chunk = (line + "\n").getBytes(UTF_8);
            try {
                out.write((Integer.toHexString(chunk.length) + "\r\n").getBytes(ISO_8859_1));
                out.write(chunk);
                out.write('\r');
                out.write('\n');
            } catch (IOException error) {
                throw new UncheckedIOException(error);
            }
        });
        out.write("0\r\n\r\n".getBytes(ISO_8859_1));
    }

    private static String json(History.Entry entry) {
        return "{\"id\":" + entry.id() + ",\"time\":" + entry.time()
                + ",\"response\":" + entry.hasResponse()
                + ",\"method\":" + quote(entry.method())
                + ",\"host\":" + quote(entry.host()) + ",\"port\":" + entry.port()
                + ",\"secure\":" + entry.secure() + ",\"path\":" + quote(entry.path())
                + ",\"type\":" + quote(entry.type()) + "}";
    }

    private static String json(History.Item item) {
        return "{\"id\":" + item.id() + ",\"time\":" + item.time()
                + ",\"host\":" + quote(item.host()) + ",\"port\":" + item.port()
                + ",\"secure\":" + item.secure() + ",\"comment\":" + quote(item.comment())
                + ",\"request\":" + base64(item.request())
                + ",\"request_cut\":" + isCut(item.request())
                + ",\"response\":" + base64(item.response())
                + ",\"response_cut\":" + isCut(item.response()) + "}";
    }

    private static boolean isCut(byte[] message) {
        return message != null && message.length > MAX_MESSAGE;
    }

    private static String base64(byte[] message) {
        if (message == null) {
            return "null";
        }
        byte[] sent = isCut(message) ? Arrays.copyOf(message, MAX_MESSAGE) : message;
        return '"' + Base64.getEncoder().encodeToString(sent) + '"';
    }

    static String quote(String text) {
        StringBuilder json = new StringBuilder("\"");
        for (char c : text.toCharArray()) {
            if (c == '"' || c == '\\') {
                json.append('\\').append(c);
            } else if (c < 0x20 || Character.isSurrogate(c)) {
                json.append(String.format("\\u%04x", (int) c));
            } else {
                json.append(c);
            }
        }
        return json.append('"').toString();
    }
}
