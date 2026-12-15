# HackBot Bridge

A Burp extension that lets HackBot read the proxy HTTP history in full. It only
reads: it cannot send requests or change anything in Burp.

## Build and load

Needs Java 21 or later and Maven.

```bash
cd burp-extension && mvn package
```

In Burp: **Extensions > Installed > Add**, type **Java**, and pick
`burp-extension/target/hackbot-bridge.jar`. The Output tab must say
`Listening on http://127.0.0.1:9877`. Burp loads it again at every start.

After a new build, untick and tick **Loaded** next to the extension.

## Consent

At the first sync Burp asks whether to share the history:

- **Allow**: until Burp closes, or the extension is reloaded.
- **Always Allow**: from now on, in every Burp project.
- **Deny**: not this time.

**HackBot > Stop sharing the proxy history**, in Burp's menu bar, takes it back.

Once allowed, any program running on this computer can read the history from that
port. Web pages cannot: the server refuses requests without its own header or
with a host name that is not local. It is not reachable from the network.

## Protocol

HTTP on `127.0.0.1:9877`, GET only, described in `HistoryServer.java`. If it
changes in a way that breaks the reader, raise `API_VERSION` there and in
`backend/app/burp/extension.py`.

Messages over 20 MB are cut there, and marked. HTTP/2 messages are in the
HTTP/1-like form Burp shows.

## Without Burp

The same server with invented traffic:

```bash
mvn -q test-compile && java -cp target/classes:target/test-classes hackbot.DemoServer
```
