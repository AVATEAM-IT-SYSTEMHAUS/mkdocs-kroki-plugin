# Image Size Specification Design

**Issue:** [#75 - Option for specifying the rendered Image Size](https://github.com/AVATEAM-IT-SYSTEMHAUS/mkdocs-kroki-plugin/issues/75)

**Date:** 2025-12-04

**Status:** Validated Design

## Problem Statement

Users need to control the display dimensions of rendered Kroki diagrams in HTML output. Currently, diagrams render at their native size, which can be problematic when:
- Embedding complex diagrams in constrained spaces
- Maintaining consistent sizing across multiple diagrams
- Preserving aspect ratio while scaling

The Kroki API itself doesn't provide sizing options for certain diagram types (PlantUML, Mermaid), so this must be handled at the HTML rendering layer.

## Design Goals

1. Add `display-width` and `display-height` options for fence blocks
2. Support all three tag formats: `img`, `object`, and inline `svg`
3. Filter display options before sending to Kroki API (Kroki doesn't understand them)
4. Smart unit handling: default to pixels if no unit specified
5. Configurable prefix for display options (default: `display-`)
6. Preserve aspect ratio when only one dimension is specified (browser default behavior)

## Configuration Changes

### File: `kroki/config.py`

Add new configuration option to `KrokiPluginConfig`:

```python
display_option_prefix: str = "display-"
```

**Purpose:** Controls which fence block options are filtered as display-only (not sent to Kroki).

**Default:** `"display-"` (matches issue discussion consensus)

**Flexibility:** Users can customize if they prefer different naming conventions

## Option Parsing & Separation

### Strategy

When rendering diagrams, split fence block options into two categories:

1. **Kroki options** - Sent to Kroki API (options without the display prefix)
2. **Display options** - Used for HTML rendering only (options with display prefix, stripped)

### Example

```markdown
```kroki-mermaid {display-width=500 display-height=300 no-transparency=false}
graph TD
    A --> B
```
```

Parsed as:
- **Kroki options:** `{"no-transparency": "false"}`
- **Display options:** `{"width": "500", "height": "300"}`

### Smart Unit Handling

For `display-width` and `display-height` values:

| Input | Output | Logic |
|-------|--------|-------|
| `500` | `500px` | Pure number → append `px` |
| `50%` | `50%` | Contains non-digits → use as-is |
| `20em` | `20em` | Contains non-digits → use as-is |
| `10.5rem` | `10.5rem` | Contains non-digits → use as-is |

**Implementation:** Use regex `^\d+$` to detect pure numbers.

## HTML Rendering Implementation

### File: `kroki/render.py`

Add helper methods to `ContentRenderer` class:

#### 1. Option Splitting

```python
def _split_options(
    self,
    options: dict[str, str],
    prefix: str
) -> tuple[dict[str, str], dict[str, str]]:
    """
    Split options into Kroki options and display options.

    Args:
        options: All fence block options
        prefix: Display option prefix (e.g., "display-")

    Returns:
        (kroki_options, display_options)
        Display options have prefix stripped from keys
    """
    kroki_opts = {}
    display_opts = {}

    for key, value in options.items():
        if key.startswith(prefix):
            # Remove prefix: "display-width" → "width"
            stripped_key = key[len(prefix):]
            display_opts[stripped_key] = value
        else:
            kroki_opts[key] = value

    return kroki_opts, display_opts
```

#### 2. Unit Handling

```python
def _apply_display_size(self, value: str) -> str:
    """
    Add default 'px' unit if value is pure number.

    Args:
        value: Size value (e.g., "500", "50%", "20em")

    Returns:
        Value with unit (e.g., "500px", "50%", "20em")
    """
    if value.isdigit():
        return f"{value}px"
    return value
```

#### 3. Size Attribute Generation

```python
def _generate_size_attributes(self, display_options: dict[str, str]) -> str:
    """
    Generate HTML width/height attributes from display options.

    Args:
        display_options: {"width": "500", "height": "300"}

    Returns:
        HTML attribute string (e.g., 'width="500px" height="300px"')
    """
    attrs = []

    if "width" in display_options:
        value = self._apply_display_size(display_options["width"])
        attrs.append(f'width="{value}"')

    if "height" in display_options:
        value = self._apply_display_size(display_options["height"])
        attrs.append(f'height="{value}"')

    return " ".join(attrs)
```

### Modify Existing Rendering Logic

#### For `img` Tag Format

Current:
```python
return f'<img alt="Kroki" src="{image_url}" />'
```

Updated:
```python
size_attrs = self._generate_size_attributes(display_options)
if size_attrs:
    return f'<img alt="Kroki" src="{image_url}" {size_attrs} />'
else:
    return f'<img alt="Kroki" src="{image_url}" />'
```

#### For `object` Tag Format

Current:
```python
return f'<object id="Kroki" type="{media_type}" data="{url}" style="max-width:100%"></object>'
```

Updated:
```python
size_attrs = self._generate_size_attributes(display_options)
if size_attrs:
    return f'<object id="Kroki" type="{media_type}" data="{url}" {size_attrs} style="max-width:100%"></object>'
else:
    return f'<object id="Kroki" type="{media_type}" data="{url}" style="max-width:100%"></object>'
```

#### For Inline `svg` Format

Current flow:
1. Parse SVG using `defusedxml.ElementTree.fromstring()`
2. Add `preserveAspectRatio="xMaxYMax meet"` and `id="Kroki"` attributes
3. Serialize back to string

Updated flow:
1. Parse SVG using `defusedxml.ElementTree.fromstring()`
2. Add `preserveAspectRatio="xMaxYMax meet"` and `id="Kroki"` attributes
3. **If display options present:** Add/override `width` and `height` attributes on root `<svg>` element
4. Serialize back to string

Implementation:
```python
# After parsing SVG root element
if "width" in display_options:
    value = self._apply_display_size(display_options["width"])
    root.set("width", value)

if "height" in display_options:
    value = self._apply_display_size(display_options["height"])
    root.set("height", value)
```

## Data Model Changes

### File: `kroki/common.py`

Consider adding `display_options` field to `KrokiImageContext` dataclass:

```python
@dataclass(frozen=True)
class KrokiImageContext:
    """Context for rendering a Kroki image."""

    diagram_type: str
    diagram_source: str
    options: dict[str, str]  # Kroki API options only
    display_options: dict[str, str] = field(default_factory=dict)  # NEW
    indent: str = ""
```

**Benefits:**
- Makes display options explicit throughout pipeline
- Separates concerns early (parsing vs rendering)
- Type-safe access to display options

**Alternative:** Pass display options separately to rendering methods (simpler if we want to avoid changing the dataclass).

## Data Flow

```
Markdown fence block
        ↓
MarkdownParser.replace_kroki_blocks()
        ↓
Parse fence options: {display-width=500, no-transparency=false}
        ↓
ContentRenderer.render_kroki_block()
        ↓
Split options using display_option_prefix:
  - Kroki options: {no-transparency=false}
  - Display options: {width=500}
        ↓
KrokiClient.get_image_url(kroki_options)
  ← Only Kroki options sent to API
        ↓
ContentRenderer._image_response(display_options)
        ↓
Apply display options to HTML:
  - img/object: Add width/height attributes
  - svg: Modify <svg> element attributes
        ↓
Return HTML with size constraints
```

## Implementation Files Summary

| File | Changes | Complexity |
|------|---------|------------|
| `kroki/config.py` | Add `display_option_prefix` config field | Low |
| `kroki/render.py` | Add option splitting, unit handling, attribute generation | Medium |
| `kroki/common.py` | (Optional) Add `display_options` to `KrokiImageContext` | Low |
| `kroki/client.py` | No changes needed | None |

## Usage Examples

### Example 1: Fixed Pixel Size

```markdown
```kroki-plantuml {display-width=400 display-height=300}
@startuml
Alice -> Bob: Hello
@enduml
```
```

Renders as:
```html
<img alt="Kroki" src="..." width="400px" height="300px" />
```

### Example 2: Percentage Width (Responsive)

```markdown
```kroki-mermaid {display-width=80%}
graph TD
    A --> B
```
```

Renders as:
```html
<img alt="Kroki" src="..." width="80%" />
```

Note: Height omitted → browser preserves aspect ratio.

### Example 3: Custom Units

```markdown
```kroki-graphviz {display-width=20em display-height=15em}
digraph G {
    A -> B
}
```
```

Renders as:
```html
<img alt="Kroki" src="..." width="20em" height="15em" />
```

### Example 4: Mixed with Kroki Options

```markdown
```kroki-plantuml {display-width=500 no-transparency=false theme=sketchy}
@startuml
Alice -> Bob: Hello
@enduml
```
```

- **Sent to Kroki:** `no-transparency=false&theme=sketchy`
- **HTML attributes:** `width="500px"`

## Testing Considerations

### Unit Tests

1. **Option splitting logic:**
   - Test with default prefix `display-`
   - Test with custom prefix
   - Test with no display options
   - Test with only display options

2. **Unit handling:**
   - Pure numbers → adds `px`
   - Percentages preserved
   - Custom units preserved

3. **Attribute generation:**
   - Both width and height
   - Only width
   - Only height
   - Empty options

### Integration Tests

1. **Tag format compatibility:**
   - Test with `tag_format=img`
   - Test with `tag_format=object`
   - Test with `tag_format=svg`

2. **Kroki API isolation:**
   - Verify display options NOT sent to Kroki
   - Verify Kroki options ARE sent correctly

3. **Real rendering:**
   - Build test site with various size configurations
   - Verify HTML output matches expectations

## Backwards Compatibility

This change is **fully backwards compatible**:
- New config option has sensible default
- Existing fence blocks without display options work unchanged
- No breaking changes to API or behavior

## Future Enhancements (Not in Scope)

- CSS class support: `display-class=diagram-large`
- Style attribute support: `display-style="border: 1px solid black"`
- Aspect ratio locking: `display-preserve-aspect-ratio=true`
- Responsive breakpoints: `display-width-mobile=100% display-width-desktop=50%`

## Decision Log

| Question | Decision | Rationale |
|----------|----------|-----------|
| Support all tag formats? | Yes | Users expect consistent behavior |
| How to handle units? | Smart defaulting (B) | Flexible but simple |
| Aspect ratio behavior? | Browser default (A) | Simple, predictable |
| Filtering strategy? | Configurable prefix (C) | Maximum flexibility |
| Inline SVG approach? | Modify element (A) | Clean, leverages existing parsing |

## References

- [Issue #75](https://github.com/AVATEAM-IT-SYSTEMHAUS/mkdocs-kroki-plugin/issues/75)
- [Kroki Documentation](https://kroki.io/)
- [MkDocs Plugin Development](https://www.mkdocs.org/dev-guide/plugins/)
