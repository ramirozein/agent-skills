# C++

## Match ownership to lifetime

Check the target's language standard and its standard library together. For example, when supporting multiple toolchains, check `__cpp_lib_expected` from `<version>` before relying on C++23 `std::expected`. Keep the project's existing error contract on older targets.

- Use value members and standard containers when their destruction and copy behavior already express the type's contract. This keeps special member functions implicit where possible.
- Tie acquired resources to objects that release them on scope exit (RAII). Prefer a single owner. Use shared ownership only when independent owners genuinely control the lifetime together.
- Accept a small view such as `std::string_view` by value for temporary access. Check the underlying storage before saving a view in a member, capturing it in deferred work, or returning it. Extending a view's lifetime does not extend its backing storage.
- Use `std::optional<T>` for a normal missing result. When a caller needs a diagnostic, follow the project's error convention. Preserve the distinction between an unrecognized label and a scanner failure.

## Retain a scanned copy code

This C++23 parser receives a view into a reusable scanner buffer. The scanner can ignore labels of other kinds but must flag a missing code for manual entry. The checkout queue needs an owned code after the next scan.

```cpp
#include <expected>
#include <string>
#include <string_view>

enum class LabelError { wrong_kind, missing_code };

[[nodiscard]] std::expected<std::string, LabelError>
parse_copy_code(std::string_view label) {
    constexpr std::string_view prefix = "copy:";
    if (!label.starts_with(prefix)) {
        return std::unexpected(LabelError::wrong_kind);
    }

    label.remove_prefix(prefix.size());
    if (label.empty()) {
        return std::unexpected(LabelError::missing_code);
    }
    return std::string{label};
}
```

Checking the prefix also establishes that the view is long enough for `remove_prefix`. Only the successful result copies the code into owned storage. If every rejected label gets the same treatment, `std::optional<std::string>` is sufficient.

## Check the contract

Expect `wrong_kind` for an empty label, a shorter prefix, and a different prefix. Expect `missing_code` for `copy:`. Parse `copy:007`, overwrite the scanner buffer, and verify that the returned value still contains `007`.
