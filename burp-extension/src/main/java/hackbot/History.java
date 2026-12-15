package hackbot;

import java.util.Set;
import java.util.function.Consumer;

/** What the server needs from Burp: a read-only view of the proxy history. */
interface History {
    /**
     * Enough to know an item, whether its response has arrived, and whether it is
     * worth reading in full. Type is Burp's name for the kind of response, such as
     * HTML or IMAGE_PNG; empty without a response.
     */
    record Entry(int id, long time, boolean hasResponse, String method, String host,
                 int port, boolean secure, String path, String type) {}

    /** Time is in milliseconds since the epoch; response is null when missing. */
    record Item(int id, long time, String host, int port, boolean secure,
                String comment, byte[] request, byte[] response) {}

    void entries(Consumer<Entry> each);

    /** Ids that are not in the history are skipped. */
    void items(Set<Integer> ids, Consumer<Item> each);
}
