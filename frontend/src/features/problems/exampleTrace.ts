import type { TraceStep } from './Trace'

/** A worked example of the product's job, shown (and labelled as an example) before a company has data. */
export const EXAMPLE_TRACE: TraceStep[] = [
  { id: 'carrier', role: 'cause', metric: 'Carrier delay', department: 'Fulfilment', change: '+2.5 h',
    when: 'Mon 09:00' },
  { id: 'late', role: 'affected', metric: 'Late deliveries', department: 'Fulfilment', change: '+31%',
    when: 'same hour' },
  { id: 'tickets', role: 'affected', metric: 'Support tickets', department: 'Customer Care', change: '+48%',
    when: '3 h later' },
  { id: 'repeat', role: 'noticed', metric: 'Repeat orders', department: 'Web & Product', change: '−9%',
    when: '1 day later' },
]
