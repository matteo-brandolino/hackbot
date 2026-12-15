package hackbot;

import static java.nio.charset.StandardCharsets.ISO_8859_1;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.net.ConnectException;
import java.net.Socket;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Consumer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class HistoryServerTest {
    private final AtomicInteger asked = new AtomicInteger();
    private final List<String> log = new ArrayList<>();
    private boolean consent = true;
    private History history = DemoServer.sample();
    private HistoryServer server;

    @BeforeEach
    void start() throws IOException {
        History current = new History() {
            public void entries(Consumer<Entry> each) { history.entries(each); }
            public void items(Set<Integer> ids, Consumer<Item> each) { history.items(ids, each); }
        };
        server = new HistoryServer(0, current, () -> {
            asked.incrementAndGet();
            return consent;
        }, log::add);
    }

    @AfterEach
    void stop() throws IOException {
        server.close();
    }

    private HttpResponse<String> get(String path) throws Exception {
        var request = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + server.port() + path))
                .version(HttpClient.Version.HTTP_1_1).header("X-HackBot", "1").build();
        return HttpClient.newHttpClient().send(request, HttpResponse.BodyHandlers.ofString());
    }

    private String raw(String request) throws IOException {
        try (Socket socket = new Socket("127.0.0.1", server.port())) {
            socket.getOutputStream().write(request.getBytes(ISO_8859_1));
            socket.shutdownOutput();
            return new String(socket.getInputStream().readAllBytes(), ISO_8859_1);
        }
    }

    @Test
    void statusNeedsNoConsent() throws Exception {
        assertEquals("{\"name\":\"hackbot-bridge\",\"api\":2}", get("/status").body());
        assertEquals(0, asked.get());
    }

    @Test
    void indexListsEveryItem() throws Exception {
        String[] lines = get("/index").body().split("\n");
        assertEquals(7, lines.length);
        assertEquals("{\"id\":1,\"time\":1765700000001,\"response\":true,\"method\":\"GET\","
                + "\"host\":\"shop.example.com\",\"port\":443,\"secure\":true,\"path\":\"/\","
                + "\"type\":\"HTML\"}", lines[0]);
        assertTrue(lines[6].contains("\"response\":false"), lines[6]);
        assertTrue(lines[6].endsWith("\"type\":\"\"}"), lines[6]);
    }

    @Test
    void itemsAreByteExact() throws Exception {
        String line = get("/items?ids=3,99").body();
        assertEquals(1, line.lines().count());
        String encoded = line.replaceFirst("(?s).*\"response\":\"([^\"]*)\".*", "$1");
        byte[] response = Base64.getDecoder().decode(encoded);
        assertTrue(new String(response, ISO_8859_1).endsWith(new String(DemoServer.BINARY, ISO_8859_1)));
    }

    @Test
    void missingResponseAndAwkwardComment() throws Exception {
        String line = get("/items?ids=5").body();
        assertTrue(line.contains("\"response\":null"), line);
        assertTrue(line.contains("\"comment\":\"try \\\"IDOR\\\" here\\u000a\\ud83d\\ude87\""), line);
    }

    @Test
    void hugeMessageIsCutAndMarked() throws Exception {
        history = new DemoServer.Fixed(List.of(
                DemoServer.item(1, "/big", "text/plain", new byte[HistoryServer.MAX_MESSAGE])));
        String line = get("/items?ids=1").body();
        assertTrue(line.contains("\"response_cut\":true"));
        assertTrue(line.contains("\"request_cut\":false"));
    }

    @Test
    void denialSendsNothing() throws Exception {
        consent = false;
        for (String path : List.of("/index", "/items?ids=1")) {
            var response = get(path);
            assertEquals(403, response.statusCode());
            assertEquals("{\"error\":\"Denied in Burp\"}", response.body());
        }
    }

    @Test
    void webPagesAreRefusedBeforeAsking() throws Exception {
        String local = "Host: localhost:9877\r\n";
        String ours = "X-HackBot: 1\r\n";
        for (String headers : List.of(
                "Host: evil.example\r\n" + ours,
                "Host: localhost.evil.example\r\n" + ours,
                ours,
                local,
                local + ours + "Origin: http://localhost\r\n")) {
            String answer = raw("GET /index HTTP/1.1\r\n" + headers + "\r\n");
            assertTrue(answer.startsWith("HTTP/1.1 400 "), headers + answer);
        }
        assertTrue(raw("OPTIONS /index HTTP/1.1\r\n" + local + ours + "\r\n").startsWith("HTTP/1.1 405 "));
        assertTrue(raw("POST /index HTTP/1.1\r\n" + local + ours + "\r\n").startsWith("HTTP/1.1 405 "));
        assertEquals(0, asked.get());
    }

    @Test
    void malformedRequestsDoNotStopTheServer() throws Exception {
        assertTrue(raw("nonsense").startsWith("HTTP/1.1 400 "));
        assertTrue(raw("\r\n\r\n").startsWith("HTTP/1.1 4"));
        assertEquals(400, get("/items?ids=abc").statusCode());
        assertEquals(400, get("/items").statusCode());
        assertEquals(404, get("/other").statusCode());
        assertEquals(200, get("/status").statusCode());
    }

    @Test
    void failureHalfWayIsNotAShorterHistory() {
        history = new History() {
            public void entries(Consumer<Entry> each) {
                each.accept(new Entry(1, 1, true, "GET", "h", 80, false, "/", "HTML"));
                throw new IllegalStateException("Burp project closed");
            }
            public void items(Set<Integer> ids, Consumer<Item> each) {}
        };
        assertThrows(IOException.class, () -> get("/index"));
        assertTrue(log.getFirst().contains("Burp project closed"));
    }

    @Test
    void idRanges() {
        assertEquals(Set.of(1, 2, 3, 7), HistoryServer.parseIds("ids=1-3,7"));
        assertNull(HistoryServer.parseIds("ids=3-1"));
        assertNull(HistoryServer.parseIds("ids=1-999999999"));
        assertNull(HistoryServer.parseIds("ids="));
    }

    @Test
    void closingFreesThePort() throws Exception {
        server.close();
        assertThrows(ConnectException.class, () -> get("/status"));
        assertFalse(log.stream().anyMatch(line -> line.contains("accept")));
    }
}
