"""Response examples shown in /docs for app/routes_anomalies.py (P2-41)."""
ANOMALIES_EXAMPLE = {'counts': {'sales': 1, 'inventory': 0, 'expense': 0}, 'anomalies': [{'anomaly_id': 42, 'type': 'sales', 'severity': 'critical', 'metric_date': '2026-10-15', 'observed_value': 75150.0, 'expected_value': 14305.86, 'size_pct': 425.31, 'evidence': {'z_score': 10.5}, 'detected_at': '2026-10-31T12:00:00+00:00'}]}
ANOMALY_ONE_EXAMPLE = {'anomaly_id': 42, 'type': 'sales', 'severity': 'critical', 'metric_date': '2026-10-15', 'observed_value': 75150.0, 'expected_value': 14305.86, 'size_pct': 425.31, 'evidence': {'z_score': 10.5}, 'detected_at': '2026-10-31T12:00:00+00:00'}
ANOMALY_RUN_EXAMPLE = {'status': 'completed', 'sales': 1, 'inventory': 2, 'expense': 0, 'total': 3}
