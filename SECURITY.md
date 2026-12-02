# Security policy

## Reporting a vulnerability

Please **do not** open a public issue for security problems. Use GitHub's
private reporting instead: **Security → Report a vulnerability** in this
repository. You will get an answer as soon as possible; this is a hobby
project, so please allow a few days.

Helpful details: Line Speed and Home Assistant version, what an attacker could
do and how to reproduce it.

## Good to know

* Line Speed opens no port, offers no web page and no API of its own. It only
  makes outgoing connections: to `www.speedtest.net` (server list, HTTPS) and to
  the chosen test server (HTTP, like `speedtest-cli`). The test data is random
  bytes; nothing from Home Assistant is sent.
* Test servers are taken from the server list of Speedtest.net or from the saved
  option; only `http://` and `https://` addresses are accepted. Answers of the
  test server are only counted, never interpreted.
* No accounts, keys or passwords. The last values are stored in
  `.storage/line_speed.<entry id>` and removed when the entry is deleted.
* A test runs in its own thread with a time limit (at most 30 s per direction plus
  warm-up); unloading the integration stops it within a fraction of a second.
* The message of the last error (attribute `last_error_message`) is cut to 250
  characters and not stored by the recorder.
