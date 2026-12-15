package hackbot;

import java.util.Set;
import java.util.function.Consumer;

/** What the server needs from Burp: a read-only view of the proxy history. */
interface History {
    /** Enough to know an item and whether its response has arrived. */
    record Entry(int id, long time, boolean hasResponse) {}

    /** Time is in milliseconds since the epoch; response is null when missing. */
    record Item(int id, long time, String host, int port, boolean secure,
                String comment, byte[] request, byte[] response) {}

    void entries(Consumer<Entry> each);

    /** Ids that are not in the history are skipped. */
    void items(Set<Integer> ids, Consumer<Item> each);
}
