# Java

## Give a value a stable meaning

- Use a record for a value whose components define its identity. Use a class with explicit operations when identity persists through state changes. Keep framework-specific mapping outside the value.
- Enforce invariants during construction so all creation paths agree. Distinguish an absent value from a valid empty collection. Avoid silently dropping malformed entries.
- A final reference can still point to mutable data. Copy a collection at the boundary when the caller can change it later. If the elements are mutable, decide whether each element also needs a snapshot.
- Keep streams focused on transformations. Use a loop when early exits, ordering of effects, or failure handling would be hard to follow in a pipeline. Close owned resources with try-with-resources.

## Capture a reading list

Check the build toolchain and the configured `--release` target. This Java 21+ example preserves order and allows repeated titles. A preview needs the first title, and an empty reading list is valid.

```java
import java.util.List;
import java.util.Optional;

public record ReadingList(List<String> titles) {
    public ReadingList {
        titles = List.copyOf(titles);
        if (titles.stream().anyMatch(String::isBlank)) {
            throw new IllegalArgumentException("A title cannot be blank");
        }
    }

    public Optional<String> firstTitle() {
        return titles.isEmpty() ? Optional.empty() : Optional.of(titles.getFirst());
    }
}
```

The compact constructor assigns the checked copy to the record component when construction completes. `List.copyOf` rejects a null list or null entry. Its shallow copy is sufficient for immutable strings. Wrapping the original list in an unmodifiable view would still expose subsequent edits through the original reference.

`List.getFirst()` expresses order directly and throws on an empty list, so the method handles that case explicitly. On Java 17 the same guard works with `get(0)`. Keep the preview's fallback text in the presentation layer.

## Check the contract

Construct a list from a mutable draft and clear the draft. Verify that the first title, order, and duplicates survive and that mutation through the accessor fails. Check that an empty list yields an empty optional. Reject blank and null entries separately.
