# Desk interface design tokens and state contract

The dark terminal palette is retained. The CSS root defines spacing (4, 8, 12, 16 px), small/medium/large radii, relative type sizes, minimum control and touch sizes, raised surface, muted text, focus ring, warning and success colors. Existing cards, forms, tables, controls and research status components consume these shared tokens. Chart colors retain separate semantic up/down/entry/stop/target meanings.

Every state includes readable text; color is supplemental. Shared state values: loading, ready, empty, unavailable, stale, blocked, error. Feed, imported research, scheduled research, paper storage, continuous worker and reference comparison use explicit semantic states. Paper and model outputs never authorize real orders.

Mobile paper setup table retains explicit table/row/cell semantics despite stacked layout. Keyboard skip target is focusable; all input and scroll-region labels remain available. Automated fixture coverage includes 320 px text scaling, keyboard, 390/768/1440 px screenshots, populated/unavailable research and axe checks. Independent manual assistive-technology and representative-user acceptance remain separate gates.

Solid card surface replaces decorative gradient to allow automated contrast determination. Paper tables are hidden when empty while their named keyboard regions retain explicit state text; populated data tables use scoped column headers. Relative type sizes and 320px/200% root-text fixture coverage supplement 21 standard scans. This is still not manual screen-reader certification.
