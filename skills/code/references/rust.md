# Rust

## Make ownership visible in the signature

Check the crate's `edition` and `rust-version` in `Cargo.toml`, including workspace inheritance. Rust 2024 starts at 1.85. A newer compiler can still build a crate on an older edition, and individual features may require a later compiler.

- For read-only access, accept `&str` or `&[T]` when the operation only needs text or a sequence. Take ownership when the callee must retain or consume the value. Use `&mut T` for an exclusive update.
- Before cloning to satisfy the borrow checker, identify which value must outlive which owner. Shortening a borrow or separating lookup from mutation may express the intent directly. An owned copy is useful when the result must survive the original collection.
- Use `Option<T>` for an expected absence and `Result<T, E>` when callers need to handle failure. A fallible lookup can return `Result<Option<T>, E>`. Propagate errors with `?` where the caller can act on them.
- Use an enum and an exhaustive `match` for a closed set of outcomes. Reach for a trait when independent implementations share a meaningful contract. A lookup over data already in memory needs only a function.

## Find a copy by its code

The catalog owns the titles and codes. A caller needs to inspect the first match and may discard the search text immediately.

```rust
struct LibraryCopy {
    code: String,
    title: String,
}

fn find_copy<'a>(copies: &'a [LibraryCopy], code: &str) -> Option<&'a LibraryCopy> {
    copies.iter().find(|copy| copy.code == code)
}
```

The lifetime ties the result to the catalog slice. Giving the query the same lifetime would unnecessarily restrict the caller. If a later step replaces the catalog, carry a stable identifier or an owned value across that step.

If the caller also needs to suppress blank titles, Rust 1.88+ on edition 2024 can combine the lookup and the display condition in a let chain. Keeping this check in the caller preserves the rule that the first matching copy wins.

```rust
fn display_title<'a>(copies: &'a [LibraryCopy], code: &str) -> Option<&'a str> {
    if let Some(copy) = find_copy(copies, code)
        && !copy.title.trim().is_empty()
    {
        return Some(&copy.title);
    }
    None
}
```

## Check the contract

Check an empty slice, a missing code, and two matching entries. If the first title is blank, the display result should be absent even when the second title is usable. Create the query inside a narrower scope and read the matched title after the query drops. This catches an unnecessarily restrictive lifetime at compile time.
