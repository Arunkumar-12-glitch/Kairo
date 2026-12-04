// Plain-language definitions shown next to the terms Kairo uses (ui/InfoTip). One place, so every screen
// explains a term the same way.
export const GLOSSARY = {
  normalRange:
    "The range a metric usually stays in at this time of day and week. Kairo learns it from the metric's own " +
    'history, so it needs no thresholds set by hand.',
  problem:
    'A metric left its normal range and stayed out long enough to matter. Kairo opens a problem, traces it ' +
    'back to where it started and gives it to the department that owns the cause.',
  cause:
    'The metric where the change started. Kairo only considers metrics joined by confirmed connections, and ' +
    'only ones that changed before the metric someone noticed.',
  affected: 'A metric that changed because of the cause, further along the confirmed connections.',
  confidence:
    'How sure Kairo is about the cause. High means the timing, the size of each change and the connections all ' +
    'agree. Low means they disagree, so check the cause before acting.',
  share:
    "How much of the change each metric explains. 'Not explained' is the part no metric in view accounts for.",
  connection:
    'A confirmed link between two metrics, such as carrier delay leading to late deliveries. Kairo follows ' +
    'connections to trace a change back to its cause.',
  signOff:
    'Kairo suggests connections from the data. A suggestion is only used once the lead of each department ' +
    'involved confirms it.',
  waitingOnYou: 'Problems where the next step belongs to you or your department.',
  simulatedTime:
    'This is a sample company. Its data comes from a simulator with its own clock, which you can pause, speed ' +
    'up or skip forward on the Sandbox screen.',
  scope:
    'What you see depends on your roles. Metrics and problems from other departments are hidden, but Kairo ' +
    'still tells you when a cause lies outside your view.',
} as const

export type Term = keyof typeof GLOSSARY
