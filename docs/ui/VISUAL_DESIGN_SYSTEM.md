# Visual design system

The desktop workspace uses the OFFLINK palette with Peridot-inspired rounded controls, split layouts and restrained lime accents. This guide describes the design merged through PR #55. Earlier wireframes and release screenshots record their respective milestones. [Design history](../product/PERIDOT_BRAND_REVIEW.md)

## Color and hierarchy

| Light theme role | Token or example | Application |
| --- | --- | --- |
| Canvas and working surface | White `#FFFFFF` | Page, table rows, input fields |
| Neutral surface and outline | `#F6F6F7`, `#D6D8DC` | Top navigation, metadata tags, panel borders |
| Graphite and charcoal | `#0B0B0C`, `#2B2F34` | Headings, current navigation pill, primary actions and hover |
| Lime and pale green | `#D2EF8A`, `#E8F2DD` | Signature action orb, selected categories, tinted introductions |
| Semantic colors | Success, warning, danger | Labeled readiness badges, notices and destructive actions |

Use a graphite pill with light text for signature actions. Lime draws attention to the arrow, checkmark or selection. Use an outlined pill for secondary actions and retain the danger treatment for **Delete from SSD**. File-format pills carry a readable extension as well as their own color. Use theme tokens for surfaces, text, borders and focus across light, dark and high contrast modes.

## Typography and composition

Bundle Poppins for headings, Lexend for interface and reading text, and JetBrains Mono for code. Retain system fallbacks and font licenses for offline use. Give the introductory heading tighter tracking and a fluid size. Home scales its heading from 2.35 to 4.5 rem. Use smaller, quieter type for metadata.

The wide shell has a rounded horizontal navigation bar, centered within an 80 rem maximum width. The active tab is a filled pill. Split layouts pair the main task with a quieter rounded supporting panel on the right. Use pale tints and subtle line patterns on introductions, thin borders around surfaces, and minimal shadows. Home’s readiness panel shares the light supporting-panel treatment used across the workspace.

At narrow widths, stack panels in reading order and collapse navigation into the labeled menu. Keep table overflow inside its focusable container. Preserve local icon and cover fallbacks, visible focus, reduced motion and text scaling. [Screen specifications](SCREEN_SPECS.md) · [Shared components](COMPONENT_SPEC.md) · [Accessibility and responsive behavior](ACCESSIBILITY_AND_RESPONSIVE.md)
