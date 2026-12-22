# C#

## Match the project and host

Check the target frameworks and any inherited language settings in the project and `Directory.Build.props`. A pinned SDK in `global.json` selects build tools. Check the actual target before adopting a runtime API. Keep existing public constructors and binding behavior when refactoring a library.

Check runtime support separately from the minimum versions needed for a feature. For new projects, target a supported LTS or STS release unless consumer constraints require otherwise. In existing projects, keep the declared target and report an unsupported runtime as a finding.

- Inject dependencies shared by an instance through its constructor. With C# 12 or later, a primary constructor keeps simple wiring visible. Use an explicit constructor when validation, initialization order, or compatibility warrants it. Captured primary constructor parameters are mutable. Use a `readonly` field if the reference must stay fixed.
- Pass values that vary per call, such as a copy code or cancellation token, to the method. A Minimal API handler can also receive registered services as parameters. Keep service resolution out of business logic.
- Follow the host's lifetime model. ASP.NET Core supplies a scope per request. A singleton background worker that needs scoped services should create and dispose a scope per unit of work. In a desktop app, identify who owns the scope before relying on its lifetime.
- Await I/O and forward cancellation. Let the container dispose services it creates. Use `using` or `await using` for resources the operation owns.

## Check an active loan

The example requires C# 12 for primary constructors and .NET 8 APIs for `TimeProvider`. Support for .NET 8 and .NET 9 ended on November 10, 2026. An active loan has a due date. A returned copy or one with no loan has none. The decision uses the branch's calendar date at the start of the query.

```csharp
#nullable enable
using System;
using System.Threading;
using System.Threading.Tasks;

public interface IActiveLoanReader
{
    Task<DateOnly?> FindDueDateAsync(string copyCode, CancellationToken cancellationToken);
}

public sealed class LoanQueries(IActiveLoanReader reader, TimeProvider clock)
{
    public async Task<bool> IsOverdueAsync(
        string copyCode, TimeZoneInfo branchZone, CancellationToken cancellationToken)
    {
        var localNow = TimeZoneInfo.ConvertTime(clock.GetUtcNow(), branchZone);
        var today = DateOnly.FromDateTime(localNow.DateTime);
        var dueOn = await reader.FindDueDateAsync(copyCode, cancellationToken);
        return dueOn is DateOnly date && date < today;
    }
}
```

The interface isolates the storage operation. The query can stay concrete. If a report already supplies a fixed date, pass that value directly and keep the clock in the reporting workflow.

## Register services in the host

In an ASP.NET Core application with an existing `ActiveLoanReader` adapter that uses request-scoped storage, register these services in `Program.cs` before `builder.Build()`. Reuse existing registrations where available.

```csharp
builder.Services.AddSingleton(TimeProvider.System);
builder.Services.AddScoped<IActiveLoanReader, ActiveLoanReader>();
builder.Services.AddScoped<LoanQueries>();
```

Keep the reader and query within the request scope. A Minimal API handler can accept `LoanQueries` and `CancellationToken` directly. For a manually composed application, construct the query with its dependencies without adding a container.

## Check the contract

- Construct the query with a test reader and a `TimeProvider` that overrides `GetUtcNow()`. At 00:30 UTC on April 11, a branch at UTC−06:00 is still on April 10. A loan due April 10 becomes overdue at 06:00 UTC. An absent due date stays false.
- Check that the reader receives the supplied token. A canceled read or a storage failure must propagate to the caller.
- Exercise the real registrations in a host test with scope validation enabled. Resolve the query twice in one scope and once in a second scope. Only the first two resolutions should share an instance.
