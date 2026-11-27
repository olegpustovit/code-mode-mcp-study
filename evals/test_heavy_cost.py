import copy
import unittest

from heavy_cost import measure, measure_e8


def cohort():
    return {'rows': [dict(task=f'heavy-{app}-{i}', arm=arm, repeat=rep,
            usage=dict(input_tokens=3 * factor, cached_input_tokens=factor,
                       cache_write_input_tokens=factor, output_tokens=factor),
            **{'pass': True, 'exit': 0, 'contaminated': [], 'teardown_error': None,
               'shell_commands': 0, 'http_429': 0})
            for app in ('nudge', 'moneybag') for i in range(1, 6)
            for arm, factor in [('codemode', 1), ('direct', 3)] for rep in range(3)]}


class CostChecks(unittest.TestCase):
    def test_dimension_bound_and_missing_coverage(self):
        data = cohort()
        self.assertTrue(measure(data)['pass_'])
        data['rows'][0]['usage']['output_tokens'] = 1000
        self.assertFalse(measure(data)['pass_'])
        with self.assertRaises(ValueError):
            measure({'rows': data['rows'][:-1]})
        duplicate = copy.deepcopy(data)
        duplicate['rows'][-1] = duplicate['rows'][0]
        with self.assertRaises(ValueError):
            measure(duplicate)

    def test_reported_cost_and_failed_run(self):
        data = cohort()
        for row in data['rows']:
            row['usage']['reported_cost_usd'] = .1 if row['arm'] == 'codemode' else .3
        result = measure(data)
        self.assertTrue(result['pass_'])
        self.assertEqual(result['basis'], 'client_reported_usd')
        data['rows'][0]['pass'] = False
        self.assertFalse(measure(data)['pass_'])
        data['rows'][0]['usage']['reported_cost_usd'] = float('nan')
        with self.assertRaises(ValueError):
            measure(data)

    def test_zero_price_dimension_and_invalid_usage(self):
        data = cohort()
        for row in data['rows']:
            row['usage']['output_tokens'] = 0
        self.assertTrue(measure(data)['pass_'])
        data['rows'][0]['usage']['output_tokens'] = 1
        self.assertFalse(measure(data)['pass_'])
        data['rows'][0]['usage']['input_tokens'] = 0
        with self.assertRaises(ValueError):
            measure(data)


class PublishedPriceChecks(unittest.TestCase):
    def test_explicit_model_short_context_and_missing_ttl(self):
        data = cohort()
        data.update(client="codex", model="gpt-6.1-sol")
        for row in data['rows']:
            row['usage']['cache_write_input_tokens'] = 0
        result = measure(data)
        self.assertTrue(result['pass_'])
        self.assertEqual(result['basis'], 'published_api_equivalent_standard_short_context')
        self.assertIsNone(result['reported_usd'])
        self.assertAlmostEqual(result['estimated_api_usd']['direct'] / result['estimated_api_usd']['codemode'], 3)
        data['rows'][0]['usage']['input_tokens'] = 272001
        bounded = measure(data)
        self.assertEqual(bounded['basis'], 'published_api_equivalent_conservative_context_bounds')
        self.assertIsNone(bounded['estimated_api_usd'])
        self.assertGreater(bounded['api_usd_bounds']['codemode']['total_upper'], bounded['api_usd_bounds']['codemode']['total_lower'])
        data['rows'][0]['usage']['input_tokens'] = 3
        data['rows'][0]['usage']['cache_write_input_tokens'] = 1
        with self.assertRaisesRegex(ValueError, 'TTL'):
            measure(data)

    def test_default_model_does_not_get_an_inferred_price_card(self):
        data = cohort()
        data.update(client="codex", model="codex default")
        self.assertEqual(measure(data)['basis'], 'price_independent_paired_bound_on_median_ratio')


class MedianCostChecks(unittest.TestCase):
    def test_e8_compares_host_and_raw_independently(self):
        data = cohort()
        controls = [row for row in data['rows'] if row['arm'] == 'direct']
        data['rows'] = [row for row in data['rows'] if row['arm'] == 'codemode']
        data['rows'] += [dict(row, arm="host") for row in copy.deepcopy(controls)]
        results = measure_e8(data)
        self.assertEqual(results['raw']['status'], 'unmeasurable')
        self.assertTrue(results['host']['pass_'])
        self.assertIn('host', results['host']['token_totals'])
        data['rows'] += [dict(row, arm="raw") for row in controls]
        data['rows'][-1]['pass'] = False
        results = measure_e8(data)
        self.assertTrue(results['host']['pass_'])
        self.assertEqual(results['raw']['status'], 'invalid cohort')

    def test_reported_cost_gates_median_and_preserves_total(self):
        data = cohort()
        for row in data['rows']:
            row['usage']['reported_cost_usd'] = .1 if row['arm'] == 'codemode' else .3
        data['rows'][0]['usage']['reported_cost_usd'] = 100
        result = measure(data)
        self.assertTrue(result['pass_'])
        self.assertGreater(result['reported_usd']['codemode'], result['reported_usd']['direct'])
        self.assertAlmostEqual(result['cost_ratio_or_upper_bound'], 1/3)
        self.assertEqual(result['metric'], 'median_cost_per_run')

    def test_api_estimate_also_gates_median(self):
        data = cohort()
        data.update(client='codex', model='gpt-6.1-sol')
        for row in data['rows']:
            row['usage']['cache_write_input_tokens'] = 0
        data['rows'][0]['usage']['output_tokens'] = 1000
        result = measure(data)
        self.assertTrue(result['pass_'])
        self.assertGreater(result['estimated_api_usd']['codemode'], result['estimated_api_usd']['direct'])
        self.assertAlmostEqual(result['cost_ratio_or_upper_bound'], 1/3)


class ConservativeContextChecks(unittest.TestCase):
    def test_large_direct_inputs_use_lower_cost_bound(self):
        data = cohort()
        data.update(client='codex', model='gpt-6.1-sol')
        for row in data['rows']:
            row['usage']['cache_write_input_tokens'] = 0
            if row['arm'] == 'direct':
                row['usage']['input_tokens'] = 300000
        result = measure(data)
        self.assertTrue(result['pass_'])
        self.assertGreater(result['api_usd_bounds']['direct']['median_upper'], result['api_usd_bounds']['direct']['median_lower'])
        self.assertEqual(result['api_usd_bounds']['codemode']['median_upper'], result['api_usd_bounds']['codemode']['median_lower'])
        self.assertIsNone(result['estimated_api_usd'])
