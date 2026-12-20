Runtime initialization {#runtime}
======================

Chromium libraries assume a process that Chrome usually sets up. A
Foundation program must create the same objects, in this order, and keep
them alive until the libraries are done.

Minimum sequence
----------------

1. `foundation::InitializeAllocator()` as the first statement in `main()`,
   before other threads start. This turns on BackupRefPtr for the malloc
   partition. Without it, `raw_ptr<T>` has no use-after-free protection.
   The call traps if BackupRefPtr cannot be enabled. Check
   `foundation::BackupRefPtrActive()` afterwards if you want to log the
   result.
2. `base::AtExitManager` for the rest of `main()`. Keep it alive until
   objects that register exit callbacks are destroyed.
   `net::GetSuggestedFilename` and `net::GenerateFileName` need it.
3. `base::CommandLine::Init(argc, argv)` before APIs that read the process
   command line.
4. `base::FeatureList::InitInstance("", "")` before feature-gated code.
5. A `base::SingleThreadTaskExecutor` on the main thread. Use
   `base::MessagePumpType::IO` if the thread watches file descriptors or
   runs `net::URLRequest`.
6. `base::ThreadPoolInstance::CreateAndStartWithDefaultParams("name")`
   before posting thread-pool tasks.

For HTTP, also create a `net::URLRequestContext` and keep the I/O
executor and any `base::RunLoop` alive while requests run. Destroy
requests and the context before shutting the thread pool down:

```cpp
base::ThreadPoolInstance::Get()->Shutdown();
```

The repository smoke program and `examples/cmake-consumer/main.cc` show
this sequence.

Locale
------

On Linux, set a UTF-8 process locale with `setlocale(LC_ALL, "")` before
APIs that return non-ASCII file names, including
`net::GetSuggestedFilename`.

What Foundation does not start
------------------------------

Foundation does not start Chrome, a browser profile, a cookie store UI,
or system proxy integration for you. The HTTP examples pass
`net::ConfiguredProxyResolutionService::CreateDirect()` so requests go
direct. Choose a proxy configuration explicitly when the program needs
one.

`CreateDirect()` and the rest of this page are process requirements, not
a claim that every Chromium service is initialized. Follow the comments
on the type you construct.
