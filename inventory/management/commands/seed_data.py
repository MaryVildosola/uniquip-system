from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from accounts.models import User
from inventory.models import Category, Equipment
from reservations.models import Reservation, BorrowingRecord, Notification


class Command(BaseCommand):
    help = 'Seeds realistic sample data including users, categories, equipment, reservations, borrowings, and notifications'

    def add_arguments(self, parser):
        parser.add_argument('--clear', action='store_true', help='Clear existing sample records before re-seeding')

    def handle(self, *args, **options):
        if options.get('clear'):
            self.stdout.write("Clearing existing transactions and equipment...")
            Notification.objects.all().delete()
            BorrowingRecord.objects.all().delete()
            Reservation.objects.all().delete()
            Equipment.objects.all().delete()

        self.stdout.write("Seeding comprehensive sample data...")

        # -------------------------------------------------------------
        # 1. Categories
        # -------------------------------------------------------------
        categories_data = [
            {'code': 'LAB', 'name': 'Laboratory & Scientific', 'icon': 'bi-cpu', 'description': 'Oscilloscopes, power supplies, multimeters, and scientific test sensors'},
            {'code': 'IT', 'name': 'Computing & IT Hardware', 'icon': 'bi-laptop', 'description': 'High-performance laptops, mobile workstations, switches, and developer kits'},
            {'code': 'AV', 'name': 'Audio / Visual Media', 'icon': 'bi-camera-video', 'description': 'Cinema cameras, mirrorless kits, projectors, and professional wireless microphones'},
            {'code': 'SPORTS', 'name': 'Sports Equipment', 'icon': 'bi-trophy', 'description': 'Tournament basketballs, volleyball sets, badminton kits, and physical education gear'},
            {'code': 'BOOKS', 'name': 'Books & Reference Materials', 'icon': 'bi-journal-bookmark', 'description': 'Technical handbooks, university course reserves, and research encyclopedias'},
            {'code': 'OPT', 'name': 'Optics & Precision Measurement', 'icon': 'bi-speedometer2', 'description': 'Compound microscopes, spectrophotometers, and 3D laser distance meters'},
            {'code': 'SURV', 'name': 'Surveying & Geospatial Tools', 'icon': 'bi-compass', 'description': 'Electronic total stations, RTK mapping drones, and multi-GNSS field navigators'},
            {'code': 'ROBO', 'name': 'Robotics & Lab Kits', 'icon': 'bi-robot', 'description': 'Collaborative robot arms, embedded AI boards, and mechatronics platforms'},
        ]

        categories = {}
        for cdata in categories_data:
            cat, _ = Category.objects.get_or_create(code=cdata['code'], defaults=cdata)
            categories[cdata['code']] = cat

        # -------------------------------------------------------------
        # 2. Users (Admin, Custodians, Faculty, Students)
        # -------------------------------------------------------------
        users_config = [
            # Administrators (Web Portal Only)
            {
                'username': 'admin',
                'password': 'admin123',
                'email': 'admin@university.edu',
                'first_name': 'System',
                'last_name': 'Administrator',
                'role': User.Role.ADMIN,
                'is_staff': True,
                'is_superuser': True,
                'department': 'Office of Academic Infrastructure & IT Services',
                'student_or_employee_id': 'ADMIN-001',
                'contact_number': '+63 917 000 0001',
            },
            {
                'username': 'admin_vp',
                'password': 'admin123',
                'email': 'rmendoza@university.edu',
                'first_name': 'Dr. Roberto',
                'last_name': 'Mendoza',
                'role': User.Role.ADMIN,
                'is_staff': True,
                'department': 'Office of the Vice Chancellor for Research',
                'student_or_employee_id': 'EMP-ADMIN-002',
                'contact_number': '+63 917 000 0002',
            },
            # Category Custodians
            {
                'username': 'elena_torres',
                'password': 'custodian123',
                'email': 'etorres@university.edu',
                'first_name': 'Engr. Elena',
                'last_name': 'Torres',
                'role': User.Role.CUSTODIAN,
                'is_staff': True,
                'department': 'ECE & Robotics Innovation Lab Custody',
                'student_or_employee_id': 'EMP-2021-108',
                'contact_number': '+63 918 100 1003',
            },
            {
                'username': 'carlos_reyes',
                'password': 'custodian123',
                'email': 'creyes@university.edu',
                'first_name': 'Carlos',
                'last_name': 'Reyes',
                'role': User.Role.CUSTODIAN,
                'is_staff': True,
                'department': 'Sports & Multimedia Custody Office',
                'student_or_employee_id': 'EMP-2022-215',
                'contact_number': '+63 918 100 1002',
            },
            {
                'username': 'custodian',
                'password': 'custodian123',
                'email': 'custodian@university.edu',
                'first_name': 'Maria',
                'last_name': 'Santos',
                'role': User.Role.CUSTODIAN,
                'is_staff': True,
                'department': 'Central Property & Equipment Custodian Services',
                'student_or_employee_id': 'EMP-CUST-101',
                'contact_number': '+63 918 100 1001',
            },
            # Faculty Borrowers
            {
                'username': 'prof_garcia',
                'password': 'borrower123',
                'email': 'rgarcia@university.edu',
                'first_name': 'Prof. Ramon',
                'last_name': 'Garcia',
                'role': User.Role.FACULTY,
                'department': 'Department of Computer Science & Robotics Lab',
                'student_or_employee_id': 'EMP-2019-042',
                'contact_number': '+63 920 333 4455',
            },
            {
                'username': 'dr_alvarez',
                'password': 'borrower123',
                'email': 'calvarez@university.edu',
                'first_name': 'Dr. Carmen',
                'last_name': 'Alvarez',
                'role': User.Role.FACULTY,
                'department': 'College of Medicine & Molecular Research Center',
                'student_or_employee_id': 'EMP-FAC-405',
                'contact_number': '+63 921 555 6677',
            },
            # Student Borrowers
            {
                'username': 'john_doe',
                'password': 'borrower123',
                'email': 'johndoe@university.edu',
                'first_name': 'John',
                'last_name': 'Doe',
                'role': User.Role.STUDENT,
                'department': 'College of Engineering - BS Computer Engineering',
                'student_or_employee_id': '2024-10293',
                'contact_number': '+63 917 123 4567',
            },
            {
                'username': 'jane_smith',
                'password': 'borrower123',
                'email': 'janesmith@university.edu',
                'first_name': 'Jane',
                'last_name': 'Smith',
                'role': User.Role.STUDENT,
                'department': 'Department of Physical Sciences & Applied Math',
                'student_or_employee_id': '2025-20491',
                'contact_number': '+63 918 987 6543',
            },
            {
                'username': 'mark_tan',
                'password': 'borrower123',
                'email': 'mtan@university.edu',
                'first_name': 'Mark',
                'last_name': 'Tan',
                'role': User.Role.STUDENT,
                'department': 'Department of Broadcast Media & Communication',
                'student_or_employee_id': '2023-30512',
                'contact_number': '+63 922 777 8899',
            },
            {
                'username': 'sarah_lee',
                'password': 'borrower123',
                'email': 'slee@university.edu',
                'first_name': 'Sarah',
                'last_name': 'Lee',
                'role': User.Role.STUDENT,
                'department': 'Institute of Civil & Geodetic Engineering',
                'student_or_employee_id': '2024-11882',
                'contact_number': '+63 923 888 9900',
            },
        ]

        users = {}
        for udata in users_config:
            pwd = udata.pop('password')
            user, created = User.objects.get_or_create(username=udata['username'], defaults=udata)
            user.set_password(pwd)
            for k, v in udata.items():
                setattr(user, k, v)
            user.save()
            users[user.username] = user

        # Assign categories to custodians
        users['elena_torres'].assigned_categories.set([categories['ROBO'], categories['LAB']])
        users['carlos_reyes'].assigned_categories.set([categories['SPORTS'], categories['AV']])
        users['custodian'].assigned_categories.set([categories['IT'], categories['BOOKS'], categories['OPT'], categories['SURV']])

        # -------------------------------------------------------------
        # 3. Equipment Items (Standard ALL vs High-Value FACULTY_ONLY)
        # -------------------------------------------------------------
        items_data = [
            # LAB
            {
                'asset_code': 'UNIV-LAB-2026-001',
                'name': 'Tektronix 100MHz Digital Oscilloscope TBS1102B',
                'category': categories['LAB'],
                'item_type': 'Oscilloscope',
                'serial_number': 'TK-TBS-99214',
                'location': 'ECE Laboratory Room 304',
                'condition': Equipment.Condition.GOOD,
                'status': Equipment.Status.AVAILABLE,
                'access_level': Equipment.AccessLevel.ALL,
                'description': 'Dual-channel digital storage oscilloscope with 2GS/s sampling rate, 7-inch WVGA color display, and passive 10X voltage probes.',
            },
            {
                'asset_code': 'UNIV-LAB-2026-002',
                'name': 'Rigol Programmable DC Power Supply DP832',
                'category': categories['LAB'],
                'item_type': 'Power Supply',
                'serial_number': 'RG-DP8-11029',
                'location': 'ECE Laboratory Room 304',
                'condition': Equipment.Condition.GOOD,
                'status': Equipment.Status.BORROWED,
                'access_level': Equipment.AccessLevel.ALL,
                'description': 'Triple-output linear DC power supply with isolated channels, low ripple, and USB/LAN remote instrument interface.',
            },
            {
                'asset_code': 'UNIV-LAB-2026-003',
                'name': 'Keysight Truevolt Digital Multimeter 34461A',
                'category': categories['LAB'],
                'item_type': 'Multimeter',
                'serial_number': 'KS-344-77291',
                'location': 'Instrumentation Lab 202',
                'condition': Equipment.Condition.MAINTENANCE,
                'status': Equipment.Status.AVAILABLE,
                'access_level': Equipment.AccessLevel.ALL,
                'description': '6.5 digit precision DMM with Truevolt graphical display, trend charting, and NIST-traceable calibration testing.',
            },
            {
                'asset_code': 'UNIV-LAB-2026-004',
                'name': 'FLIR E8-XT Infrared Thermal Imaging Camera',
                'category': categories['LAB'],
                'item_type': 'Thermal Camera',
                'serial_number': 'FL-E8X-44912',
                'location': 'Thermodynamics Testing Lab',
                'condition': Equipment.Condition.GOOD,
                'status': Equipment.Status.AVAILABLE,
                'access_level': Equipment.AccessLevel.ALL,
                'description': '320x240 IR resolution thermal camera with MSX image enhancement for electrical and building inspection.',
            },
            {
                'asset_code': 'UNIV-LAB-2026-005',
                'name': 'Bio-Rad T100 Thermal Cycler PCR Machine',
                'category': categories['LAB'],
                'item_type': 'PCR Cycler',
                'serial_number': 'BR-T100-55201',
                'location': 'Molecular Biology Cleanroom B',
                'condition': Equipment.Condition.GOOD,
                'status': Equipment.Status.AVAILABLE,
                'access_level': Equipment.AccessLevel.FACULTY_ONLY,
                'description': '96-well fast reaction module with gradient temperature capability for molecular biology research. Faculty research only.',
            },

            # IT
            {
                'asset_code': 'UNIV-IT-2026-006',
                'name': 'Dell Precision 7560 Mobile Workstation (RTX A3000)',
                'category': categories['IT'],
                'item_type': 'Laptop / Mobile Workstation',
                'serial_number': 'DL-PC75-88301',
                'location': 'Engineering Dean Resource Center',
                'condition': Equipment.Condition.GOOD,
                'status': Equipment.Status.BORROWED,
                'access_level': Equipment.AccessLevel.ALL,
                'description': 'Intel Core i7-11850H, 32GB RAM, 1TB NVMe, Nvidia RTX A3000 graphics for CAD and machine learning simulations.',
            },
            {
                'asset_code': 'UNIV-IT-2026-007',
                'name': 'Apple MacBook Pro 16" M3 Max (36GB RAM, 1TB SSD)',
                'category': categories['IT'],
                'item_type': 'Laptop',
                'serial_number': 'AP-MBP-99120',
                'location': 'Multimedia Arts Editing Suite',
                'condition': Equipment.Condition.GOOD,
                'status': Equipment.Status.AVAILABLE,
                'access_level': Equipment.AccessLevel.FACULTY_ONLY,
                'description': 'Liquid Retina XDR display, 14-core CPU, 30-core GPU, high-value compute station restricted to faculty projects.',
            },
            {
                'asset_code': 'UNIV-IT-2026-008',
                'name': 'Cisco Catalyst 3850 48-Port PoE+ Gigabit Switch',
                'category': categories['IT'],
                'item_type': 'Network Switch',
                'serial_number': 'CS-CAT38-66102',
                'location': 'Network & Telecommunications Lab 105',
                'condition': Equipment.Condition.GOOD,
                'status': Equipment.Status.AVAILABLE,
                'access_level': Equipment.AccessLevel.ALL,
                'description': 'Stackable enterprise switch with integrated wireless LAN controller capability for CCNA/CCNP laboratory coursework.',
            },
            {
                'asset_code': 'UNIV-IT-2026-009',
                'name': 'Formlabs Form 3+ Stereolithography (SLA) 3D Printer',
                'category': categories['IT'],
                'item_type': '3D Printer',
                'serial_number': 'FL-FM3-11928',
                'location': 'Advanced Prototyping MakerSpace',
                'condition': Equipment.Condition.GOOD,
                'status': Equipment.Status.AVAILABLE,
                'access_level': Equipment.AccessLevel.ALL,
                'description': 'Industrial-quality resin 3D printer with 25-micron laser spot size for rapid biomedical and mechanical prototyping.',
            },

            # AV
            {
                'asset_code': 'UNIV-AV-2026-010',
                'name': 'Sony Alpha 7 IV Full-Frame Mirrorless Kit',
                'category': categories['AV'],
                'item_type': 'Camera Kit',
                'serial_number': 'SN-A7M4-33829',
                'location': 'Multimedia Production Studio Lab',
                'condition': Equipment.Condition.GOOD,
                'status': Equipment.Status.AVAILABLE,
                'access_level': Equipment.AccessLevel.FACULTY_ONLY,
                'description': '33MP Full-Frame sensor with 28-70mm lens, dual battery pack, carrying case, high-value production kit restricted to Faculty.',
            },
            {
                'asset_code': 'UNIV-AV-2026-011',
                'name': 'Blackmagic Pocket Cinema Camera 6K Pro',
                'category': categories['AV'],
                'item_type': 'Cinema Camera',
                'serial_number': 'BM-PC6K-77112',
                'location': 'Media Arts Equipment Cage',
                'condition': Equipment.Condition.GOOD,
                'status': Equipment.Status.BORROWED,
                'access_level': Equipment.AccessLevel.FACULTY_ONLY,
                'description': 'Super 35 HDR sensor, built-in motorized ND filters, dual native ISO, paired with Sigma 18-35mm f/1.8 Art lens. Restricted to Faculty.',
            },
            {
                'asset_code': 'UNIV-AV-2026-012',
                'name': 'Epson PowerLite 2250U 5000-Lumen Projector',
                'category': categories['AV'],
                'item_type': 'Multimedia Projector',
                'serial_number': 'EP-PL22-55019',
                'location': 'AV Storage Hall B',
                'condition': Equipment.Condition.FAIR,
                'status': Equipment.Status.RESERVED,
                'access_level': Equipment.AccessLevel.ALL,
                'description': 'Full HD 1080p widescreen wireless projector with HDMI cable, travel bag, and wireless presenter clicker.',
            },
            {
                'asset_code': 'UNIV-AV-2026-013',
                'name': 'Rode Wireless PRO Dual Wireless Microphone System',
                'category': categories['AV'],
                'item_type': 'Audio System',
                'serial_number': 'RD-WPRO-88123',
                'location': 'Broadcast Journalism Booth',
                'condition': Equipment.Condition.GOOD,
                'status': Equipment.Status.AVAILABLE,
                'access_level': Equipment.AccessLevel.ALL,
                'description': 'Dual-channel wireless mic kit with 32-bit float on-board recording, timecode sync, and smart charging case.',
            },

            # SPORTS
            {
                'asset_code': 'UNIV-SPORT-2026-022',
                'name': 'Wilson NCAA Official Composite Leather Basketball (Size 7)',
                'category': categories['SPORTS'],
                'item_type': 'Basketball',
                'serial_number': 'WL-BB-88102',
                'location': 'University Gymnasium Equipment Room',
                'condition': Equipment.Condition.GOOD,
                'status': Equipment.Status.AVAILABLE,
                'access_level': Equipment.AccessLevel.ALL,
                'description': 'Official NCAA size and weight indoor game basketball with composite moisture-absorbing cover and dual-cushion core.',
            },
            {
                'asset_code': 'UNIV-SPORT-2026-023',
                'name': 'Yonex Astrox 88D Pro Badminton Tournament Kit (Pair & Tube)',
                'category': categories['SPORTS'],
                'item_type': 'Badminton Kit',
                'serial_number': 'YN-BDM-33012',
                'location': 'University Gymnasium Equipment Room',
                'condition': Equipment.Condition.GOOD,
                'status': Equipment.Status.AVAILABLE,
                'access_level': Equipment.AccessLevel.ALL,
                'description': 'Includes 2x graphite badminton rackets strung at 26 lbs, carrying thermal bag, and 1 tube of Aerosensa feather shuttlecocks.',
            },

            # BOOKS
            {
                'asset_code': 'UNIV-BOOK-2026-024',
                'name': 'Modern Robotics: Mechanics, Planning, and Control (Lynch & Park)',
                'category': categories['BOOKS'],
                'item_type': 'Reference Textbook',
                'serial_number': 'ISBN-978-1107156302',
                'location': 'Main Library Engineering Reserves',
                'condition': Equipment.Condition.GOOD,
                'status': Equipment.Status.AVAILABLE,
                'access_level': Equipment.AccessLevel.ALL,
                'description': 'Hardcover university reference textbook on robotic kinematics, statics, trajectory generation, and manipulator dynamics.',
            },
            {
                'asset_code': 'UNIV-BOOK-2026-025',
                'name': 'Digital Signal Processing: Principles, Algorithms & Applications 4th Ed',
                'category': categories['BOOKS'],
                'item_type': 'Reference Textbook',
                'serial_number': 'ISBN-978-0131873742',
                'location': 'Main Library Engineering Reserves',
                'condition': Equipment.Condition.GOOD,
                'status': Equipment.Status.AVAILABLE,
                'access_level': Equipment.AccessLevel.ALL,
                'description': 'Standard electrical and computer engineering reference covering discrete-time signals, z-transforms, and filter design.',
            },

            # OPT
            {
                'asset_code': 'UNIV-OPT-2026-014',
                'name': 'Olympus CX23 Binocular Compound Microscope',
                'category': categories['OPT'],
                'item_type': 'Microscope',
                'serial_number': 'OL-CX23-44120',
                'location': 'Biology Research Center Lab 1',
                'condition': Equipment.Condition.GOOD,
                'status': Equipment.Status.AVAILABLE,
                'access_level': Equipment.AccessLevel.ALL,
                'description': 'LED illuminated binocular educational microscope with plan achromat 4x, 10x, 40x, and 100x oil-immersion objectives.',
            },
            {
                'asset_code': 'UNIV-OPT-2026-015',
                'name': 'Leica DISTO S910 3D Laser Measurement Sensor',
                'category': categories['OPT'],
                'item_type': 'Laser Meter',
                'serial_number': 'LC-DS9-99014',
                'location': 'Architecture & Design Drafting Room',
                'condition': Equipment.Condition.GOOD,
                'status': Equipment.Status.RESERVED,
                'access_level': Equipment.AccessLevel.ALL,
                'description': 'Point-to-Point (P2P) technology laser distance meter, captures 3D DXF coordinates up to 300 meters distance.',
            },

            # SURV
            {
                'asset_code': 'UNIV-SURV-2026-016',
                'name': 'Topcon GM-50 Total Station Geodetic Surveyor',
                'category': categories['SURV'],
                'item_type': 'Total Station',
                'serial_number': 'TP-GM5-12093',
                'location': 'Geodetic Survey Equipment Depot',
                'condition': Equipment.Condition.GOOD,
                'status': Equipment.Status.AVAILABLE,
                'access_level': Equipment.AccessLevel.ALL,
                'description': 'Fast distance measurement unit with reflectorless EDM up to 500m, Bluetooth sync, and dual-axis compensation.',
            },
            {
                'asset_code': 'UNIV-SURV-2026-017',
                'name': 'DJI Matrice 300 RTK Aerial Mapping Drone',
                'category': categories['SURV'],
                'item_type': 'Survey Drone',
                'serial_number': 'DJ-M300-44910',
                'location': 'Geodetic Survey Equipment Depot',
                'condition': Equipment.Condition.GOOD,
                'status': Equipment.Status.BORROWED,
                'access_level': Equipment.AccessLevel.FACULTY_ONLY,
                'description': 'Centimeter-level positioning RTK commercial drone with Zenmuse P1 full-frame photogrammetry camera payload. Faculty research only.',
            },
            {
                'asset_code': 'UNIV-SURV-2026-018',
                'name': 'Garmin GPSMAP 66sr Multi-GNSS Field Navigator',
                'category': categories['SURV'],
                'item_type': 'Handheld GPS',
                'serial_number': 'GM-66SR-88219',
                'location': 'Geology Field Work Storage',
                'condition': Equipment.Condition.GOOD,
                'status': Equipment.Status.AVAILABLE,
                'access_level': Equipment.AccessLevel.ALL,
                'description': 'Multi-band technology and expanded GNSS support (GPS, GLONASS, Galileo, QZSS) with preloaded TopoActive maps.',
            },

            # ROBO
            {
                'asset_code': 'UNIV-ROBO-2026-019',
                'name': 'Universal Robots UR3e 6-Axis Robotic Arm',
                'category': categories['ROBO'],
                'item_type': 'Collaborative Robot',
                'serial_number': 'UR-3E-77192',
                'location': 'Robotics & Mechatronics Hub Room 101',
                'condition': Equipment.Condition.GOOD,
                'status': Equipment.Status.RESERVED,
                'access_level': Equipment.AccessLevel.FACULTY_ONLY,
                'description': 'Ultra-lightweight tabletop collaborative robot with 3kg payload, 500mm reach, and built-in force/torque sensor. Faculty only.',
            },
            {
                'asset_code': 'UNIV-ROBO-2026-020',
                'name': 'NVIDIA Jetson AGX Orin 64GB Developer Kit',
                'category': categories['ROBO'],
                'item_type': 'Embedded AI Board',
                'serial_number': 'NV-AGX-33102',
                'location': 'Autonomous Systems Research Lab',
                'condition': Equipment.Condition.GOOD,
                'status': Equipment.Status.AVAILABLE,
                'access_level': Equipment.AccessLevel.ALL,
                'description': '275 TOPS AI performance module for edge robotic computing, ROS2 integration, and real-time computer vision.',
            },
            {
                'asset_code': 'UNIV-LAB-2026-021',
                'name': 'Legacy Agilent Spectrum Analyzer 8591E',
                'category': categories['LAB'],
                'item_type': 'Spectrum Analyzer',
                'serial_number': 'AG-8591-00219',
                'location': 'Warehouse Archives Storage B',
                'condition': Equipment.Condition.DAMAGED,
                'status': Equipment.Status.DEACTIVATED,
                'access_level': Equipment.AccessLevel.ALL,
                'is_active': False,
                'description': 'Decommissioned analog RF spectrum analyzer archived for parts and historical inventory reconciliation.',
            },
        ]

        equipment_dict = {}
        for item_data in items_data:
            code = item_data['asset_code']
            eq, created = Equipment.objects.get_or_create(asset_code=code, defaults=item_data)
            if not created:
                for k, v in item_data.items():
                    setattr(eq, k, v)
                eq.save()
            equipment_dict[code] = eq

        # -------------------------------------------------------------
        # 4. Reservations (Pending, Approved, Rejected, Cancelled)
        # -------------------------------------------------------------
        now = timezone.now()
        reservations_data = [
            # Pending 1: John Doe (Student) requesting Oscilloscope (ALL)
            {
                'borrower': users['john_doe'],
                'equipment': equipment_dict['UNIV-LAB-2026-001'],
                'requested_start_date': now + timedelta(days=2),
                'requested_end_date': now + timedelta(days=4),
                'purpose': 'Capstone project testing: RF filter harmonics analysis and transient signal recording for Senior Design.',
                'status': Reservation.Status.PENDING,
            },
            # Pending 2: Mark Tan (Student) requesting Rode Wireless Pro (ALL)
            {
                'borrower': users['mark_tan'],
                'equipment': equipment_dict['UNIV-AV-2026-013'],
                'requested_start_date': now + timedelta(days=1, hours=4),
                'requested_end_date': now + timedelta(days=2),
                'purpose': 'On-location documentary shoot covering the University Centennial Research Innovation Fair.',
                'status': Reservation.Status.PENDING,
            },
            # Pending 3: Dr. Carmen Alvarez (Faculty) requesting Olympus Microscope (ALL)
            {
                'borrower': users['dr_alvarez'],
                'equipment': equipment_dict['UNIV-OPT-2026-014'],
                'requested_start_date': now + timedelta(days=3),
                'requested_end_date': now + timedelta(days=6),
                'purpose': 'Cell culture histology analysis for NIH-funded antimicrobial peptide efficacy study.',
                'status': Reservation.Status.PENDING,
            },
            # Approved 1: Jane Smith (Student) for Projector (ALL)
            {
                'borrower': users['jane_smith'],
                'equipment': equipment_dict['UNIV-AV-2026-012'],
                'requested_start_date': now + timedelta(days=1),
                'requested_end_date': now + timedelta(days=2),
                'purpose': 'Thesis defense presentation for Physics and Applied Mathematics graduate seminar.',
                'status': Reservation.Status.APPROVED,
                'reviewed_by': users['carlos_reyes'],
                'review_notes': 'Approved. Please pick up HDMI adapter and spare remote battery pack at AV Storage Hall B.',
                'reviewed_at': now - timedelta(hours=3),
            },
            # Approved 2: Sarah Lee (Student) for Leica DISTO (ALL)
            {
                'borrower': users['sarah_lee'],
                'equipment': equipment_dict['UNIV-OPT-2026-015'],
                'requested_start_date': now + timedelta(hours=18),
                'requested_end_date': now + timedelta(days=2),
                'purpose': 'Structural deformation and seismic baseline mapping of the Main Library facade.',
                'status': Reservation.Status.APPROVED,
                'reviewed_by': users['custodian'],
                'review_notes': 'Approved. Ensure the heavy-duty tripod is clamped securely during outdoor readings.',
                'reviewed_at': now - timedelta(hours=6),
            },
            # Approved 3: Prof. Ramon Garcia (Faculty) for UR3e Robot Arm (FACULTY_ONLY)
            {
                'borrower': users['prof_garcia'],
                'equipment': equipment_dict['UNIV-ROBO-2026-019'],
                'requested_start_date': now + timedelta(days=1),
                'requested_end_date': now + timedelta(days=3),
                'purpose': 'Collaborative robot trajectory optimization demonstration for graduate AI/Mechatronics class.',
                'status': Reservation.Status.APPROVED,
                'reviewed_by': users['elena_torres'],
                'review_notes': 'Approved for Lab 101 use only. Emergency stop button check mandatory prior to power up.',
                'reviewed_at': now - timedelta(hours=12),
            },
            # Rejected 1: John Doe requested thermal camera during calibration
            {
                'borrower': users['john_doe'],
                'equipment': equipment_dict['UNIV-LAB-2026-003'],
                'requested_start_date': now + timedelta(days=1),
                'requested_end_date': now + timedelta(days=3),
                'purpose': 'Precision resistance measurement for high-voltage sensor PCB.',
                'status': Reservation.Status.REJECTED,
                'reviewed_by': users['elena_torres'],
                'review_notes': 'Rejected: The 34461A Multimeter is currently undergoing annual calibration. Please reserve the handheld DMM in Lab 201 instead.',
                'reviewed_at': now - timedelta(days=1),
            },
            # Cancelled 1: Mark Tan cancelled duplicate booking
            {
                'borrower': users['mark_tan'],
                'equipment': equipment_dict['UNIV-AV-2026-013'],
                'requested_start_date': now + timedelta(days=5),
                'requested_end_date': now + timedelta(days=7),
                'purpose': 'Studio microphone reserve duplicate booking.',
                'status': Reservation.Status.CANCELLED,
            },
        ]

        reservations = []
        for rdata in reservations_data:
            res, _ = Reservation.objects.get_or_create(
                borrower=rdata['borrower'],
                equipment=rdata['equipment'],
                requested_start_date=rdata['requested_start_date'],
                defaults=rdata
            )
            reservations.append(res)

        # -------------------------------------------------------------
        # 5. Borrowing Records (Active, Overdue, and Historical Returned)
        # -------------------------------------------------------------
        borrowings_data = [
            # Active 1: Rigol Power Supply (John Doe - Student)
            {
                'equipment': equipment_dict['UNIV-LAB-2026-002'],
                'borrower': users['john_doe'],
                'issued_by': users['elena_torres'],
                'issued_at': now - timedelta(days=1),
                'expected_return_date': now + timedelta(days=2),
                'condition_on_release': Equipment.Condition.GOOD,
                'release_notes': 'Supplied with banana-to-alligator test clips and grounded power cable.',
                'status': BorrowingRecord.Status.ACTIVE,
            },
            # Active 2: Blackmagic Pocket Cinema 6K (Dr. Carmen Alvarez - Faculty)
            {
                'equipment': equipment_dict['UNIV-AV-2026-011'],
                'borrower': users['dr_alvarez'],
                'issued_by': users['carlos_reyes'],
                'issued_at': now - timedelta(hours=8),
                'expected_return_date': now + timedelta(days=1),
                'condition_on_release': Equipment.Condition.GOOD,
                'release_notes': 'Checked out with Sigma 18-35mm lens, 3x LP-E6 batteries, and Pelican 1510 hard case.',
                'status': BorrowingRecord.Status.ACTIVE,
            },
            # Overdue 1: Dell Mobile Workstation (Jane Smith - Student) - 18 hours overdue
            {
                'equipment': equipment_dict['UNIV-IT-2026-006'],
                'borrower': users['jane_smith'],
                'issued_by': users['custodian'],
                'issued_at': now - timedelta(days=4),
                'expected_return_date': now - timedelta(hours=18),
                'condition_on_release': Equipment.Condition.GOOD,
                'release_notes': '180W power adapter and Kensington security wire lock issued.',
                'status': BorrowingRecord.Status.OVERDUE,
            },
            # Overdue 2: DJI Matrice 300 RTK Drone (Prof. Ramon Garcia - Faculty) - 1 day overdue
            {
                'equipment': equipment_dict['UNIV-SURV-2026-017'],
                'borrower': users['prof_garcia'],
                'issued_by': users['custodian'],
                'issued_at': now - timedelta(days=5),
                'expected_return_date': now - timedelta(days=1),
                'condition_on_release': Equipment.Condition.GOOD,
                'release_notes': 'Drone airframe, 4x TB60 flight batteries, BS60 charging station, and Zenmuse P1 camera kit.',
                'status': BorrowingRecord.Status.OVERDUE,
            },
            # Overdue 3: Digital Signal Processing Book (John Doe - Student) - 1 day overdue
            {
                'equipment': equipment_dict['UNIV-BOOK-2026-025'],
                'borrower': users['john_doe'],
                'issued_by': users['custodian'],
                'issued_at': now - timedelta(days=4),
                'expected_return_date': now - timedelta(days=1),
                'condition_on_release': Equipment.Condition.GOOD,
                'release_notes': 'Hardcover reserve textbook issued for DSP coursework.',
                'status': BorrowingRecord.Status.OVERDUE,
            },
            # Returned 1: Sony A7 IV (Prof. Ramon Garcia - Faculty) - Returned Good
            {
                'equipment': equipment_dict['UNIV-AV-2026-010'],
                'borrower': users['prof_garcia'],
                'issued_by': users['carlos_reyes'],
                'issued_at': now - timedelta(days=8),
                'expected_return_date': now - timedelta(days=5),
                'returned_at': now - timedelta(days=5, hours=2),
                'condition_on_release': Equipment.Condition.GOOD,
                'condition_on_return': Equipment.Condition.GOOD,
                'release_notes': 'Complete camera kit checked out for departmental research documentation.',
                'return_notes': 'Inspected: Sensor clean, lens scratch-free, all cables accounted for.',
                'returned_by_custodian': users['carlos_reyes'],
                'status': BorrowingRecord.Status.RETURNED,
            },
            # Returned 2: Olympus Microscope (Dr. Carmen Alvarez - Faculty) - Returned Good
            {
                'equipment': equipment_dict['UNIV-OPT-2026-014'],
                'borrower': users['dr_alvarez'],
                'issued_by': users['custodian'],
                'issued_at': now - timedelta(days=12),
                'expected_return_date': now - timedelta(days=7),
                'returned_at': now - timedelta(days=7),
                'condition_on_release': Equipment.Condition.GOOD,
                'condition_on_return': Equipment.Condition.GOOD,
                'release_notes': 'Immersion oil bottle and dust cover included.',
                'return_notes': 'Objectives cleaned and dust cover returned in pristine condition.',
                'returned_by_custodian': users['custodian'],
                'status': BorrowingRecord.Status.RETURNED,
            },
            # Returned 3: Tektronix Oscilloscope (John Doe - Student) - Returned Fair
            {
                'equipment': equipment_dict['UNIV-LAB-2026-001'],
                'borrower': users['john_doe'],
                'issued_by': users['elena_torres'],
                'issued_at': now - timedelta(days=15),
                'expected_return_date': now - timedelta(days=11),
                'returned_at': now - timedelta(days=11, hours=1),
                'condition_on_release': Equipment.Condition.GOOD,
                'condition_on_return': Equipment.Condition.FAIR,
                'release_notes': '2x oscilloscope probes included.',
                'return_notes': 'Channel 1 probe ground clip wire strained but functional. Scheduled for probe wire replacement.',
                'returned_by_custodian': users['elena_torres'],
                'status': BorrowingRecord.Status.RETURNED,
            },
            # Returned 4: Topcon Total Station (Sarah Lee - Student) - Returned Good
            {
                'equipment': equipment_dict['UNIV-SURV-2026-016'],
                'borrower': users['sarah_lee'],
                'issued_by': users['custodian'],
                'issued_at': now - timedelta(days=20),
                'expected_return_date': now - timedelta(days=16),
                'returned_at': now - timedelta(days=16),
                'condition_on_release': Equipment.Condition.GOOD,
                'condition_on_return': Equipment.Condition.GOOD,
                'release_notes': 'Wooden tripod and dual prism poles included.',
                'return_notes': 'Prism poles cleaned after outdoor topographical field survey. Fully verified.',
                'returned_by_custodian': users['custodian'],
                'status': BorrowingRecord.Status.RETURNED,
            },
        ]

        borrowings = []
        for bdata in borrowings_data:
            b, _ = BorrowingRecord.objects.get_or_create(
                equipment=bdata['equipment'],
                borrower=bdata['borrower'],
                issued_at=bdata['issued_at'],
                defaults=bdata
            )
            borrowings.append(b)

        # -------------------------------------------------------------
        # 6. Sample Notifications for Borrowers and Custodians
        # -------------------------------------------------------------
        notifications_data = [
            {
                'recipient': users['jane_smith'],
                'notification_type': Notification.NotificationType.OVERDUE,
                'title': f"URGENT: Overdue Equipment {equipment_dict['UNIV-IT-2026-006'].asset_code}",
                'message': f"'{equipment_dict['UNIV-IT-2026-006'].name}' was scheduled for return on {borrowings[2].expected_return_date.strftime('%b %d, %Y %H:%M')}. Please return it immediately to avoid hold on academic clearance.",
                'is_read': False,
            },
            {
                'recipient': users['prof_garcia'],
                'notification_type': Notification.NotificationType.OVERDUE,
                'title': f"URGENT: Overdue Drone Kit {equipment_dict['UNIV-SURV-2026-017'].asset_code}",
                'message': f"'{equipment_dict['UNIV-SURV-2026-017'].name}' is past the scheduled return deadline. Please return all flight batteries and remote to the survey depot.",
                'is_read': False,
            },
            {
                'recipient': users['jane_smith'],
                'notification_type': Notification.NotificationType.RESERVATION,
                'title': 'Reservation Approved!',
                'message': f"Your reservation request for '{equipment_dict['UNIV-AV-2026-012'].name}' was approved by Carlos Reyes. Pickup location: AV Storage Hall B.",
                'is_read': True,
            },
            {
                'recipient': users['sarah_lee'],
                'notification_type': Notification.NotificationType.RESERVATION,
                'title': 'Reservation Approved!',
                'message': f"Your reservation request for '{equipment_dict['UNIV-OPT-2026-015'].name}' was approved. Check in with the custodian desk on your scheduled start time.",
                'is_read': True,
            },
            {
                'recipient': users['elena_torres'],
                'notification_type': Notification.NotificationType.RESERVATION,
                'title': 'New Reservation Pending Review',
                'message': f"John Doe submitted a reservation request for '{equipment_dict['UNIV-LAB-2026-001'].name}' ({equipment_dict['UNIV-LAB-2026-001'].asset_code}).",
                'is_read': False,
            },
            {
                'recipient': users['carlos_reyes'],
                'notification_type': Notification.NotificationType.RESERVATION,
                'title': 'New Reservation Pending Review',
                'message': f"Mark Tan submitted a reservation request for '{equipment_dict['UNIV-AV-2026-013'].name}' ({equipment_dict['UNIV-AV-2026-013'].asset_code}).",
                'is_read': False,
            },
            {
                'recipient': users['john_doe'],
                'notification_type': Notification.NotificationType.ISSUANCE,
                'title': 'Equipment Released to You',
                'message': f"'{equipment_dict['UNIV-LAB-2026-002'].name}' has been checked out. Return due by {borrowings[0].expected_return_date.strftime('%b %d, %Y %H:%M')}.",
                'is_read': True,
            },
            {
                'recipient': users['prof_garcia'],
                'notification_type': Notification.NotificationType.RETURN,
                'title': 'Return Inspection Completed',
                'message': f"'{equipment_dict['UNIV-AV-2026-010'].name}' was checked in with condition: Good. Thank you for returning university property on schedule.",
                'is_read': True,
            },
        ]

        for ndata in notifications_data:
            Notification.objects.get_or_create(
                recipient=ndata['recipient'],
                title=ndata['title'],
                defaults=ndata
            )

        self.stdout.write(self.style.SUCCESS(
            f"Successfully seeded:\n"
            f" - {User.objects.count()} Users (Admin, Custodians, Faculty, Students)\n"
            f" - {Category.objects.count()} Categories\n"
            f" - {Equipment.objects.count()} Equipment items with QR codes\n"
            f" - {Reservation.objects.count()} Reservations (Pending, Approved, Rejected, Cancelled)\n"
            f" - {BorrowingRecord.objects.count()} Borrowing records (Active, Overdue, Returned)\n"
            f" - {Notification.objects.count()} In-app notifications\n"
        ))
