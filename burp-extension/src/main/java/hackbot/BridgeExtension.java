package hackbot;

import burp.api.montoya.BurpExtension;
import burp.api.montoya.MontoyaApi;
import burp.api.montoya.http.HttpService;
import burp.api.montoya.http.message.requests.HttpRequest;
import burp.api.montoya.proxy.Proxy;
import burp.api.montoya.proxy.ProxyHttpRequestResponse;
import burp.api.montoya.ui.menu.BasicMenuItem;
import burp.api.montoya.ui.menu.Menu;
import java.io.IOException;
import java.util.Comparator;
import java.util.Set;
import java.util.function.Consumer;
import java.util.function.Supplier;

/** Lets HackBot, on this computer, read the proxy history in full. Read-only. */
public final class BridgeExtension implements BurpExtension {
    private static final int PORT = 9877;

    @Override
    public void initialize(MontoyaApi api) {
        api.extension().setName("HackBot Bridge");
        Consent consent = new Consent(api);
        HistoryServer server;
        try {
            server = new HistoryServer(PORT, new ProxyHistory(api.proxy()), consent,
                    api.logging()::logToError);
        } catch (IOException error) {
            api.logging().logToError(
                    "Port " + PORT + " is not available. Is another Burp using it?", error);
            return;
        }
        api.userInterface().menuBar().registerMenu(Menu.menu("HackBot").withMenuItems(
                BasicMenuItem.basicMenuItem("Stop sharing the proxy history")
                        .withAction(consent::revoke)));
        api.extension().registerUnloadingHandler(() -> {
            try {
                server.close();
            } catch (IOException error) {
                api.logging().logToError("Could not close the server", error);
            }
        });
        api.logging().logToOutput("Listening on http://127.0.0.1:" + PORT);
    }

    private record ProxyHistory(Proxy proxy) implements History {
        @Override
        public void entries(Consumer<Entry> each) {
            proxy.history().stream().map(ProxyHistory::summarize).forEach(each);
        }

        @Override
        public void items(Set<Integer> ids, Consumer<Item> each) {
            proxy.history(item -> ids.contains(item.id())).stream()
                    .sorted(Comparator.comparingInt(ProxyHttpRequestResponse::id))
                    .map(ProxyHistory::read)
                    .forEach(each);
        }

        private static Entry summarize(ProxyHttpRequestResponse item) {
            HttpService service = item.httpService();
            HttpRequest request = item.finalRequest();
            boolean hasResponse = item.originalResponse() != null;
            return new Entry(item.id(), time(item), hasResponse,
                    orEmpty(request::method), service.host(), service.port(), service.secure(),
                    orEmpty(request::path), hasResponse ? item.mimeType().name() : "");
        }

        /** Burp throws on the parts of a malformed request. */
        private static String orEmpty(Supplier<String> part) {
            try {
                String value = part.get();
                return value == null ? "" : value;
            } catch (RuntimeException malformed) {
                return "";
            }
        }

        private static long time(ProxyHttpRequestResponse item) {
            return item.time().toInstant().toEpochMilli();
        }

        private static Item read(ProxyHttpRequestResponse item) {
            HttpService service = item.httpService();
            String comment = item.annotations().notes();
            var response = item.originalResponse();
            return new Item(item.id(), time(item), service.host(), service.port(),
                    service.secure(), comment == null ? "" : comment,
                    item.finalRequest().toByteArray().getBytes(),
                    response == null ? null : response.toByteArray().getBytes());
        }
    }
}
