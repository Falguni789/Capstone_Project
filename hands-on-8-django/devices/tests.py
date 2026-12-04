from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from io import StringIO

from .models import Device


class DeviceModelTests(TestCase):
	def make_device(self, **overrides):
		values = {
			'device_id': 'RTR-101',
			'device_name': 'Chennai Edge Router',
			'device_type': Device.DeviceType.ROUTER,
			'ip_address': '192.168.10.11',
			'location': 'Chennai',
		}
		values.update(overrides)
		return Device.objects.create(**values)

	def test_status_defaults_to_online(self):
		device = self.make_device()

		self.assertEqual(device.status, Device.Status.ONLINE)

	def test_device_id_must_be_unique(self):
		self.make_device()

		with self.assertRaises(IntegrityError):
			with transaction.atomic():
				self.make_device(device_name='Duplicate ID')

	def test_string_representation_includes_id_and_name(self):
		device = self.make_device()

		self.assertEqual(str(device), 'RTR-101 - Chennai Edge Router')


class DeviceAdminTests(TestCase):
	def test_device_is_registered_with_crud_columns_and_filters(self):
		self.assertTrue(admin.site.is_registered(Device))
		device_admin = admin.site._registry[Device]

		self.assertEqual(
			device_admin.list_display,
			(
				'device_id',
				'device_name',
				'device_type',
				'ip_address',
				'status',
				'location',
			),
		)
		self.assertEqual(
			device_admin.search_fields, ('device_id', 'device_name', 'ip_address')
		)
		self.assertEqual(device_admin.list_filter, ('device_type', 'status'))
		self.assertEqual(device_admin.ordering, ('device_id',))

	def test_authenticated_admin_changelist_exposes_device_crud(self):
		admin_user = get_user_model().objects.create_superuser(
			username='test-admin',
			email='test-admin@example.invalid',
			password=None,
		)
		Device.objects.create(
			device_id='RTR-ADMIN',
			device_name='Admin Test Router',
			device_type=Device.DeviceType.ROUTER,
			ip_address='192.168.30.11',
			location='Chennai',
		)
		self.client.force_login(admin_user)

		response = self.client.get(reverse('admin:devices_device_changelist'))

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, 'Admin Test Router')
		self.assertContains(response, 'Add device')
		self.assertContains(response, 'Search devices')
		self.assertContains(response, 'By device type')
		self.assertContains(response, 'By status')
		self.assertContains(response, reverse('admin:devices_device_add'))


class DeviceDashboardTests(TestCase):
	def create_device(self, device_id, name, device_type, ip, status, location):
		return Device.objects.create(
			device_id=device_id,
			device_name=name,
			device_type=device_type,
			ip_address=ip,
			status=status,
			location=location,
		)

	def setUp(self):
		self.create_device(
			'RTR-201',
			'Chennai Edge Router',
			Device.DeviceType.ROUTER,
			'192.168.20.11',
			Device.Status.ONLINE,
			'Chennai',
		)
		self.create_device(
			'SWT-202',
			'Bengaluru Core Switch',
			Device.DeviceType.SWITCH,
			'10.20.20.12',
			Device.Status.OFFLINE,
			'Bengaluru',
		)
		self.create_device(
			'SRV-203',
			'Chennai App Server',
			Device.DeviceType.SERVER,
			'172.16.20.13',
			Device.Status.ONLINE,
			'Chennai',
		)

	def test_dashboard_uses_database_totals_and_add_device_admin_link(self):
		response = self.client.get(reverse('devices:dashboard'))

		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.context['total_devices'], 3)
		self.assertEqual(response.context['online_count'], 2)
		self.assertEqual(response.context['offline_count'], 1)
		self.assertEqual(response.context['location_count'], 2)
		self.assertContains(response, reverse('admin:devices_device_add'))

	def test_inventory_lists_all_device_fields(self):
		response = self.client.get(reverse('devices:list'))

		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.context['result_count'], 3)
		self.assertContains(response, 'RTR-201')
		self.assertContains(response, '192.168.20.11')
		self.assertContains(response, 'Chennai')
		self.assertContains(response, 'Created')

	def test_search_matches_name_id_ip_and_location(self):
		for term, expected in (
			('App Server', 'SRV-203'),
			('RTR-201', 'RTR-201'),
			('10.20.20.12', 'SWT-202'),
			('Bengaluru', 'SWT-202'),
		):
			with self.subTest(term=term):
				response = self.client.get(reverse('devices:list'), {'search': term})
				self.assertEqual(response.context['result_count'], 1)
				self.assertContains(response, expected)

	def test_type_status_and_combined_filters(self):
		response = self.client.get(
			reverse('devices:list'),
			{'device_type': Device.DeviceType.ROUTER, 'status': Device.Status.ONLINE},
		)

		self.assertEqual(response.context['result_count'], 1)
		self.assertContains(response, 'RTR-201')
		self.assertNotContains(response, 'SWT-202')

	def test_invalid_filter_choices_are_ignored(self):
		response = self.client.get(
			reverse('devices:list'),
			{'device_type': 'Gateway', 'status': 'Unknown'},
		)

		self.assertEqual(response.context['result_count'], 3)
		self.assertEqual(response.context['selected_type'], '')
		self.assertEqual(response.context['selected_status'], '')

	def test_empty_inventory_and_no_match_states(self):
		Device.objects.all().delete()

		empty = self.client.get(reverse('devices:list'))
		missing = self.client.get(reverse('devices:list'), {'search': 'missing'})

		self.assertEqual(empty.context['result_count'], 0)
		self.assertContains(empty, 'No devices found')
		self.assertEqual(missing.context['result_count'], 0)
		self.assertContains(missing, 'Try adjusting the search or filters.')


class SeedDevicesCommandTests(TestCase):
	def run_seed(self):
		output = StringIO()
		call_command('seed_devices', stdout=output)
		return output.getvalue()

	def test_seed_creates_expected_device_counts(self):
		output = self.run_seed()

		self.assertIn('Created: 15; existing: 0; current total: 15', output)
		self.assertEqual(Device.objects.count(), 15)
		self.assertEqual(
			Device.objects.filter(device_type=Device.DeviceType.ROUTER).count(), 5
		)
		self.assertEqual(
			Device.objects.filter(device_type=Device.DeviceType.SWITCH).count(), 5
		)
		self.assertEqual(
			Device.objects.filter(device_type=Device.DeviceType.SERVER).count(), 5
		)
		self.assertEqual(Device.objects.filter(status=Device.Status.ONLINE).count(), 11)
		self.assertEqual(Device.objects.filter(status=Device.Status.OFFLINE).count(), 4)
		self.assertEqual(
			Device.objects.values('location').distinct().count(), 5
		)

	def test_seed_is_idempotent_and_preserves_learner_record(self):
		self.create_learner_device()

		first_output = self.run_seed()
		second_output = self.run_seed()

		self.assertIn('Created: 15; existing: 0; current total: 16', first_output)
		self.assertIn('Created: 0; existing: 15; current total: 16', second_output)
		self.assertEqual(Device.objects.count(), 16)
		learner_device = Device.objects.get(device_id='LEARNER-1')
		self.assertEqual(learner_device.device_name, 'My Existing Router')
		self.assertEqual(learner_device.location, 'Wellington')

	def test_seed_does_not_overwrite_matching_device_id(self):
		Device.objects.create(
			device_id='RTR-101',
			device_name='Learner Customized Device',
			device_type=Device.DeviceType.SERVER,
			ip_address='172.18.1.1',
			status=Device.Status.OFFLINE,
			location='Wellington',
		)

		output = self.run_seed()

		self.assertIn('Created: 14; existing: 1; current total: 15', output)
		existing = Device.objects.get(device_id='RTR-101')
		self.assertEqual(existing.device_name, 'Learner Customized Device')
		self.assertEqual(existing.device_type, Device.DeviceType.SERVER)
		self.assertEqual(existing.location, 'Wellington')

	def create_learner_device(self):
		return Device.objects.create(
			device_id='LEARNER-1',
			device_name='My Existing Router',
			device_type=Device.DeviceType.ROUTER,
			ip_address='192.168.200.1',
			status=Device.Status.ONLINE,
			location='Wellington',
		)
