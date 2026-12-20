Base: tasks, files and JSON {#using_base}
===========================

`base` is Chromium’s runtime library. Foundation’s tests cover the
pieces below. Other `base` headers are packaged and appear in the API
reference; treat untested areas as available Chromium APIs, not as
Foundation-validated features.

Tasks
-----

After the thread pool is running:

```cpp
base::ThreadPool::PostTask(FROM_HERE, base::BindOnce(&Work));
```

Use `base::ThreadPool::CreateSequencedTaskRunner` when tasks must run in
order. Mark blocking work with `base::MayBlock()`. Reply to the calling
sequence with `PostTaskAndReply`. `base::RunLoop` runs the current
thread’s task queue until `QuitClosure()` is invoked.

`base::CancelableOnceClosure` and `base::WeakPtr` cancel callbacks and
drop work after an object is destroyed. See `base/task/thread_pool.h`.

Files
-----

`base::FilePath` is the path type. Useful helpers in
`base/files/file_util.h` include `ReadFileToString`,
`ReadFileToStringWithMaxSize` and `WriteFile`.
`base::ScopedTempDir` creates a temporary directory.
`base::FileEnumerator` walks a directory.
`base::MemoryMappedFile` maps a file.
`base::ImportantFileWriter::WriteFileAtomically` writes through a
temporary file.

On Linux, `base::FilePathWatcher` can watch a path. Foundation’s patch
enables the Linux implementation without Blink. Recursive watches,
overflow and descriptor-closure races are not fully validated.

JSON
----

```cpp
auto parsed = base::JSONReader::Read(input, base::JSON_PARSE_RFC);
if (!parsed || !parsed->is_dict())
  return;
auto encoded = base::WriteJson(*parsed);
```

`JSON_PARSE_RFC` follows RFC 8259. Invalid input returns `std::nullopt`.
See `base/json/json_reader.h` for the documented deviations and options.

Command line
------------

After `base::CommandLine::Init`, read arguments from
`base::CommandLine::ForCurrentProcess()`.
