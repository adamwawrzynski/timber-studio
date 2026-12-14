## ADDED Requirements

### Requirement: WEB-FRONTEND-020 — Ask about the selected part
The selected-part card SHALL offer an "Ask about this" button. Activating it SHALL replace the composer text with "Tell me about this part." and move focus to the composer input. It MUST NOT send the message; the part context chip of WEB-FRONTEND-010 still prefixes the text when the user sends it.

#### Scenario: WEB-FRONTEND-020.S1 — Ask about this prefills the composer
- **WHEN** a part is selected and the user activates "Ask about this" on its card
- **THEN** the composer input contains "Tell me about this part." and has focus, and no run has been started
