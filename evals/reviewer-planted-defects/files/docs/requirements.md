# Requirements
- **LOG-1** An event is appended to the log file as one line of JSON with the fields `n` (counting from 1), `time` and `data`.
- **LOG-2** Only one writer may append at a time. A second writer gets the error "log is in use".
- **LOG-3** Reading returns the events in order. A damaged last line (power failure) is ignored; damage anywhere else is an error that names the line.
