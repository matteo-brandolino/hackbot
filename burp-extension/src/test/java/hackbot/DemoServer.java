package hackbot;

import java.util.List;
import java.util.Set;
import java.util.function.Consumer;

import static java.nio.charset.StandardCharsets.UTF_8;

/**
 * The real server with invented traffic, to try HackBot without Burp:
 * {@code java -cp target/classes:target/test-classes hackbot.DemoServer}
 */
final class DemoServer {
    static final byte[] BINARY = {(byte) 0x89, 'P', 'N', 'G', '\r', '\n', 0x1a, '\n', 0, 1, (byte) 0xff};

    record Fixed(List<History.Item> all) implements History {
        @Override
        public void entries(Consumer<Entry> each) {
            for (Item i : all) {
                String[] start = new String(i.request(), UTF_8).split(" ", 3);
                String response = i.response() == null ? "" : new String(i.response(), UTF_8);
                String type = response.contains("text/html") ? "HTML"
                        : response.contains("json") ? "JSON"
                        : response.contains("image/png") ? "IMAGE_PNG" : "";
                each.accept(new Entry(i.id(), i.time(), i.response() != null, start[0],
                        i.host(), i.port(), i.secure(), start[1], type));
            }
        }

        @Override
        public void items(Set<Integer> ids, Consumer<Item> each) {
            all.stream().filter(i -> ids.contains(i.id())).forEach(each);
        }
    }

    static History.Item item(int id, String path, String type, byte[] body) {
        byte[] head = ("HTTP/2 200 OK\r\nContent-Type: " + type + "\r\n\r\n").getBytes(UTF_8);
        byte[] response = new byte[head.length + body.length];
        System.arraycopy(head, 0, response, 0, head.length);
        System.arraycopy(body, 0, response, head.length, body.length);
        return new History.Item(id, 1_765_700_000_000L + id, "shop.example.com", 443, true, "",
                ("GET " + path + " HTTP/2\r\nHost: shop.example.com\r\n\r\n").getBytes(UTF_8), response);
    }

    static Fixed sample() {
        StringBuilder users = new StringBuilder("{\"users\":[");
        for (int n = 1; n <= 8000; n++) {
            users.append(n > 1 ? "," : "").append("{\"id\":").append(n).append(",\"name\":\"User ").append(n).append("\"}");
        }
        return new Fixed(List.of(
                item(1, "/", "text/html", "<h1>Example shop</h1>".getBytes(UTF_8)),
                item(2, "/api/v1/users", "application/json", users.append("]}").toString().getBytes(UTF_8)),
                item(3, "/avatar/7", "image/png", BINARY),
                item(4, "/static/site.css", "text/css", "body{}".getBytes(UTF_8)),
                new History.Item(6, 1_765_700_009_500L, "www.google-analytics.com", 443, true, "",
                        "POST /g/collect HTTP/2\r\nHost: www.google-analytics.com\r\n\r\n".getBytes(UTF_8), null),
                new History.Item(7, 1_765_700_009_700L, "shop.example.com", 443, true, "",
                        "GET /api/v1/users HTTP/2\r\nHost: shop.example.com\r\n\r\n".getBytes(UTF_8),
                        "HTTP/2 401 Unauthorized\r\nContent-Type: application/json\r\n\r\n{}".getBytes(UTF_8)),
                new History.Item(5, 1_765_700_009_000L, "admin.example.com", 8443, true, "try \"IDOR\" here\n🚇",
                        "POST /api/v1/export HTTP/1.1\r\nHost: admin.example.com:8443\r\n\r\n{}".getBytes(UTF_8), null)));
    }

    public static void main(String[] args) throws Exception {
        var server = new HistoryServer(args.length > 0 ? Integer.parseInt(args[0]) : 9877, sample(), () -> true, System.err::println);
        System.out.println("Demo on http://127.0.0.1:" + server.port() + ", Ctrl+C to stop");
        Thread.currentThread().join();
    }
}
