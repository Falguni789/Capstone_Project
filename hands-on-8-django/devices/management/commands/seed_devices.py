from django.core.management.base import BaseCommand, CommandError

from devices.models import Device

DEVICES = (
    ('RTR-101', 'Chennai Edge Router', 'Router', '192.168.10.11', 'Online', 'Chennai'),
    ('RTR-102', 'Bengaluru Branch Router', 'Router', '192.168.10.12', 'Online', 'Bengaluru'),
    ('RTR-103', 'Hyderabad Distribution Router', 'Router', '192.168.10.13', 'Offline', 'Hyderabad'),
    ('RTR-104', 'Coimbatore Gateway Router', 'Router', '192.168.10.14', 'Online', 'Coimbatore'),
    ('RTR-105', 'Mumbai Core Router', 'Router', '192.168.10.15', 'Online', 'Mumbai'),
    ('SWT-201', 'Chennai Access Switch', 'Switch', '10.20.10.21', 'Online', 'Chennai'),
    ('SWT-202', 'Bengaluru Core Switch', 'Switch', '10.20.10.22', 'Online', 'Bengaluru'),
    ('SWT-203', 'Hyderabad Floor Switch', 'Switch', '10.20.10.23', 'Online', 'Hyderabad'),
    ('SWT-204', 'Coimbatore IDF Switch', 'Switch', '10.20.10.24', 'Offline', 'Coimbatore'),
    ('SWT-205', 'Mumbai Data Center Switch', 'Switch', '10.20.10.25', 'Online', 'Mumbai'),
    ('SRV-301', 'Chennai App Server', 'Server', '172.16.10.31', 'Online', 'Chennai'),
    ('SRV-302', 'Bengaluru Database Server', 'Server', '172.16.10.32', 'Online', 'Bengaluru'),
    ('SRV-303', 'Hyderabad File Server', 'Server', '172.16.10.33', 'Offline', 'Hyderabad'),
    ('SRV-304', 'Coimbatore Monitoring Server', 'Server', '172.16.10.34', 'Online', 'Coimbatore'),
    ('SRV-305', 'Mumbai Backup Server', 'Server', '172.16.10.35', 'Offline', 'Mumbai'),
)


class Command(BaseCommand):
    help = 'Create the 15 NetPulse practice devices without changing existing rows.'

    def handle(self, *args, **options):
        created_count = 0
        existing_count = 0

        for device_id, name, device_type, ip, status, location in DEVICES:
            if device_type not in Device.DeviceType.values:
                raise CommandError(f'Unsupported device type: {device_type}')
            if status not in Device.Status.values:
                raise CommandError(f'Unsupported device status: {status}')

            _, created = Device.objects.get_or_create(
                device_id=device_id,
                defaults={
                    'device_name': name,
                    'device_type': device_type,
                    'ip_address': ip,
                    'status': status,
                    'location': location,
                },
            )
            if created:
                created_count += 1
            else:
                existing_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Created: {created_count}; existing: {existing_count}; '
                f'current total: {Device.objects.count()}'
            )
        )