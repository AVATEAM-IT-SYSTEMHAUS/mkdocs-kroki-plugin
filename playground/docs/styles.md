# Global Styles

This page demonstrates the `styles` configuration option, which applies a consistent corporate color scheme across all supported diagram types. The styles in this playground use an orange palette configured in `mkdocs.yml`:

```yaml
plugins:
  - kroki:
      styles:
        box:
          fill: "#fff3e0"
          stroke: "#e65100"
        actor:
          fill: "#ffe0b2"
          stroke: "#bf360c"
        note:
          fill: "#ffffcc"
          stroke: "#999900"
          color: "#666600"
        package:
          fill: "#fff3e0"
          stroke: "#e65100"
          color: "#bf360c"
        text:
          fill: "#333333"
          font-family: "Arial"
          font-size: "13"
        line:
          stroke: "#f57c00"
```

The `actor` element styles persons and actors separately from boxes. It maps to `skinparam Actor*` in PlantUML, `UpdateElementStyle("person", ...)` in C4, `actorBkg`/`actorBorder` in Mermaid, and `element "Person"` in Structurizr. When `actor` is not set, person elements fall back to `box` styles.

The `note` element styles note boxes in diagram types that support them. It maps to `skinparam Note*` in PlantUML/C4, and `noteBkgColor`/`noteBorderColor`/`noteTextColor` in Mermaid.

The `package` element styles package containers independently from regular boxes. It maps to `skinparam Package*` in PlantUML/C4, overriding the default `box` styles for package elements.

## PlantUML

Styles are injected as `skinparam` directives after `@startuml`.

```plantuml
@startuml
actor Customer
participant "Order Service" as Order
participant "Payment Service" as Payment
database "Inventory" as Inv

Customer -> Order: Place order
note right: New order received
Order -> Inv: Check stock
Inv --> Order: Available
Order -> Payment: Charge customer
note left of Payment: Validate card details
Payment --> Order: Confirmed
Order --> Customer: Order confirmed
@enduml
```

### Note

Quis autem vel eum iure reprehenderit qui in ea voluptate velit esse quam nihil molestiae consequatur.

```plantuml
@startuml
note "This is a floating note" as N1

note left of Alice
  This is a note
  on several lines
end note

Alice -> Bob : hello
note right of Bob
  Bob thinks about
  the request
end note

Bob --> Alice : ok
note left
  This is another note
end note
@enduml
```

### Packages

The `package` style overrides `box` defaults for package elements, allowing distinct container styling.

```plantuml
@startuml
package "Frontend" {
  [Web App]
  [Mobile App]
}

package "Backend" {
  [API Gateway]
  [Auth Service]
  [Order Service]
}

package "Data Layer" {
  [PostgreSQL]
  [Redis Cache]
}

[Web App] --> [API Gateway]
[Mobile App] --> [API Gateway]
[API Gateway] --> [Auth Service]
[API Gateway] --> [Order Service]
[Order Service] --> [PostgreSQL]
[Order Service] --> [Redis Cache]
@enduml
```

## C4 PlantUML

C4 diagrams use the same PlantUML handler.

```c4plantuml
!include <C4/C4_Context>

title Corporate System Landscape

Person(employee, "Employee", "Internal user")
System(portal, "Employee Portal", "Self-service HR and IT")
System_Ext(payroll, "Payroll Provider", "External payroll processing")

Rel(employee, portal, "Uses")
Rel(portal, payroll, "Sends payroll data to")
```

## Mermaid

Styles are injected as `%%{init: {themeVariables: ...}}%%`.

```mermaid
graph TD
    A[Customer Request] --> B{Valid?}
    B -->|Yes| C[Process Order]
    B -->|No| D[Return Error]
    C --> E[Send Confirmation]
    D --> F[Log Issue]
    E --> G[Done]
    F --> G
```

### Sequence Diagram with Notes

Notes in Mermaid sequence diagrams are styled via `noteBkgColor`, `noteBorderColor`, and `noteTextColor`.

```mermaid
sequenceDiagram
    actor User
    participant API
    participant DB

    User->>API: POST /orders
    Note right of User: Submits new order
    API->>DB: INSERT order
    Note over API,DB: Transactional write
    DB-->>API: OK
    API-->>User: 201 Created
    Note left of API: Returns order ID
```

### Entity Relationship

The `line.label-background` style sets `edgeLabelBackground` in Mermaid, giving relationship labels a matching background.

```mermaid
erDiagram
    CUSTOMER ||--o{ ORDER : places
    ORDER ||--|{ LINE_ITEM : contains
    PRODUCT ||--o{ LINE_ITEM : "is in"
    CUSTOMER ||--o{ PAYMENT : makes
    ORDER ||--|| PAYMENT : "paid by"
```

## GraphViz

Styles are injected as `node`, `edge`, and `graph` attributes.

```graphviz
digraph G {
  rankdir=LR;
  Frontend -> Gateway;
  Gateway -> AuthService;
  Gateway -> OrderService;
  OrderService -> Database;
  AuthService -> Database;
}
```

## BlockDiag

Styles are injected as `default_node_color`, `default_textcolor`, etc.

```blockdiag
blockdiag {
  Client -> LoadBalancer -> AppServer -> Database;
  Client -> LoadBalancer -> CacheServer;
  AppServer -> CacheServer;
}
```

## Nomnoml

Styles are injected as `#fill`, `#stroke`, etc. directives.

```nomnoml
[Customer] -> [Order Service]
[Order Service] -> [Inventory]
[Order Service] -> [Payment Gateway]
[Payment Gateway] -> [Bank API]
```

## D2

Styles are injected as `**.style.*` glob directives and `(** -> **)[*].style.*` for connections.

```d2
Frontend -> API Gateway: REST
API Gateway -> Auth: Validate
API Gateway -> Orders: Process
Orders -> Database: Query
Auth -> Database: Lookup
```

## Structurizr

Styles are injected into the `views > styles` block using `element` and `relationship` selectors.

```structurizr
workspace {
  model {
    user = person "User"
    webapp = softwareSystem "Web App"
    db = softwareSystem "Database"
    user -> webapp "Uses"
    webapp -> db "Reads/Writes"
  }
  views {
    systemContext webapp {
      include *
      autolayout lr
    }
  }
}
```

## Lini

Styles are injected into the top `{ }` stylesheet block: `box`, `note` and `line` become `|box|`, `|note|` and `|-|` rules, while `text` and `background` become root properties.

```lini
{ gap: 80; }
|box#client| "Client"
|box#api| "API Gateway"
|box#db| "Database"
|note#hint| "Cached for 5 minutes"
client -> api "request"
api -> db "query"
db - hint
```

### Own Stylesheet

A diagram's own stylesheet block is kept, and its rules win over the global styles.

```lini
{
  .highlight { fill: #2e7d32; stroke: #1b5e20; color: #ffffff; }
}
|box#orders| "Orders"
|box#billing| "Billing"
|box#audit| "Audit Log" .highlight
orders -> billing
billing -> audit
```

## Display Alignment with Theme Switching

When using `display-align` with dual theme styles (`styles_light`/`styles_dark`), alignment is applied via a wrapper element so that Material's `#only-light`/`#only-dark` CSS switching works correctly.

```plantuml {display-align=center}
@startuml
actor User
participant "API Gateway" as GW
participant "Backend" as BE

User -> GW: Request
GW -> BE: Forward
BE --> GW: Response
GW --> User: Response
@enduml
```

## Unsupported Types

The following diagram types don't support source-level styling and render with their default colors: ERD, DBML, Ditaa, GoAT, SVGBob, Pikchr, BPMN, Vega, VegaLite, WaveDrom, ByteField, Symbolator, WireViz, UMlet, Excalidraw. Use `no-style-inject=true` if you want to prevent any future injection attempts on these blocks.

## Opting Out

Use `no-style-inject=true` on a code block to skip style injection. This diagram uses its own colors instead of the global styles:

```mermaid no-style-inject=true
graph LR
    A[Unstyled] -->|default colors| B[Diagram]
    B --> C[No global styles applied]
```
