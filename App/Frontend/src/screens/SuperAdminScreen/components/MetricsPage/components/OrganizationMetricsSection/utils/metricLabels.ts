/**
 * Event types shown per organization, in display order, with their literal
 * i18n key (so lint:i18n sees it). A new event type needs an entry here and a
 * disclosure rule in the backend's `WEEKLY_METRICS`.
 */
export const METRIC_LABELS: { eventType: string; labelKey: string }[] = [
  { eventType: 'draw.started', labelKey: 'usage_stats.draws_started' },
  { eventType: 'item.created', labelKey: 'usage_stats.items_created' },
  { eventType: 'donator.created', labelKey: 'usage_stats.donators_created' },
  { eventType: 'customer.created', labelKey: 'usage_stats.customers_created' },
  { eventType: 'export.created', labelKey: 'platform_metrics.organizations.exports' },
]
