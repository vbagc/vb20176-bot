-- ============================================================
-- VB20176 — Schedule Sections Seed
-- 44 Electrical + 9 Mechanical sections
-- Run AFTER 02_seed_coach_master.sql
-- ============================================================

-- ── ELECTRICAL SECTIONS (44) ─────────────────────────────────
INSERT INTO schedule_sections (schedule_type, section_no, section_name, system_oem, eligible_coaches, eligible_types) VALUES

('electrical', '1',   'Line & Traction Converter (MEDHA)',
 'MEDHA Servo and Drives',
 ARRAY['C2','C4','C5','C7','C8','C10','C11','C13'],
 ARRAY['MC1','MC2']),

('electrical', '2',   'Auxiliary Converter Unit (MEDHA)',
 'MEDHA Servo and Drives',
 ARRAY['C3','C6','C9','C12'],
 ARRAY['TC']),

('electrical', '3',   'Battery Box Unit (MEDHA)',
 'MEDHA Servo and Drives',
 ARRAY['C1','E1','E2','C14'],
 ARRAY['DTC','NDTC']),

('electrical', '4',   'Brake Chopper Resistor (MEDHA)',
 'MEDHA Servo and Drives',
 ARRAY['C2','C4','C5','C7','C8','C10','C11','C13'],
 ARRAY['MC1','MC2']),

('electrical', '5',   'DC Link Earthing Switch (MEDHA)',
 'MEDHA Servo and Drives',
 ARRAY['C2','C4','C5','C7','C8','C10','C11','C13'],
 ARRAY['MC1','MC2']),

('electrical', '6',   'Pantograph (Faiveley LX 2600-VB)',
 'Faiveley Transport',
 ARRAY['C3','C6','C9','C12'],
 ARRAY['TC']),

('electrical', '7',   'Vacuum Circuit Breaker',
 NULL,
 ARRAY['C3','C6','C9','C12'],
 ARRAY['TC']),

('electrical', '8',   'Transformer Down Lead / HV Cable',
 NULL,
 ARRAY['C3','C6','C9','C12'],
 ARRAY['TC']),

('electrical', '9',   '25kV Roof-Line Inter-Car Jumper Cables',
 NULL,
 ARRAY['C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13'],
 ARRAY['MC1','MC2','TC','NDTC']),

('electrical', '10',  'AC Surge Arresters (SIEMENS)',
 'Siemens',
 ARRAY['C3','C6','C9','C12'],
 ARRAY['TC']),

('electrical', '11',  'Main Transformer',
 NULL,
 ARRAY['C3','C6','C9','C12'],
 ARRAY['TC']),

('electrical', '12',  'Traction Motor (TSA/Medha)',
 'MEDHA Servo and Drives',
 ARRAY['C2','C4','C5','C7','C8','C10','C11','C13'],
 ARRAY['MC1','MC2']),

('electrical', '13',  'TM Cable Junction Box',
 NULL,
 ARRAY['C2','C4','C5','C7','C8','C10','C11','C13'],
 ARRAY['MC1','MC2']),

('electrical', '15',  'Power Couplers – Harting',
 'Harting',
 ARRAY['C2','C3','C4','C5','C6','C7','C8','C9','C10','C11','C12','C13'],
 ARRAY['MC1','MC2','TC']),

('electrical', '16',  'Power Coupler Junction Box',
 NULL,
 ARRAY['C2','C3','C4','C5','C6','C7','C8','C9','C10','C11','C12','C13'],
 ARRAY['MC1','MC2','TC']),

('electrical', '17',  'Inter Vehicular Jumper Coupler',
 NULL,
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC']),

('electrical', '18',  'Isolation Transformer (Medha)',
 'MEDHA Servo and Drives',
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC']),

('electrical', '19',  'Master Controller (SCHALTBAU)',
 'Schaltbau',
 ARRAY['C1','C14'],
 ARRAY['DTC']),

('electrical', '20',  'Driver Console',
 NULL,
 ARRAY['C1','C14'],
 ARRAY['DTC']),

('electrical', '21',  'ECC, CRW, RMPU Panel, TCAS, EWP',
 NULL,
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC']),

('electrical', '22',  'Passenger Information System (PIS)',
 NULL,
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC']),

('electrical', '23',  'CCTV System',
 NULL,
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC']),

('electrical', '24',  'Saloon, Reading & Gangway Lights',
 NULL,
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC']),

('electrical', '25',  'Head Lights (LED)',
 NULL,
 ARRAY['C1','C14'],
 ARRAY['DTC']),

('electrical', '26',  'LED Marker Lights',
 NULL,
 ARRAY['C1','C14'],
 ARRAY['DTC']),

('electrical', '27',  'LED Flasher Lights',
 NULL,
 ARRAY['C1','C14'],
 ARRAY['DTC']),

('electrical', '28',  'PAIL Light',
 NULL,
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC']),

('electrical', '29',  'Emergency Light Unit',
 NULL,
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC']),

('electrical', '30',  'Wiper',
 NULL,
 ARRAY['C1','C14'],
 ARRAY['DTC']),

('electrical', '31',  'Roof Mounted RMPU (Sidwal SR/VB-T-18)',
 'Sidwal Refrigeration Industries',   -- ⚠️ OEM CORRECTION: Excel says "Amit Engineers" — actual OEM is Sidwal
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC']),

('electrical', '32',  'Cab AC (RMPU) – Driver''s Cab',
 'Sidwal Refrigeration Industries',
 ARRAY['C1','C14'],
 ARRAY['DTC']),

('electrical', '33',  'Earth Return JB and Return CT JB',
 NULL,
 ARRAY['C3','C6','C9','C12'],
 ARRAY['TC']),

('electrical', '33A', 'Split Core Ring CT (Roof CT) – STE',
 'STE',
 ARRAY['C3','C6','C9','C12'],
 ARRAY['TC']),

('electrical', '33B', 'Ring CT (Outdoor/Onboard CT) – STE',
 'STE',
 ARRAY['C3','C6','C9','C12'],
 ARRAY['TC']),

('electrical', '34',  'Potential Transformer (Outdoor PT) – STE',
 'STE',
 ARRAY['C3','C6','C9','C12'],
 ARRAY['TC']),

('electrical', '35',  'ERCU Ground Contact (Schunk)',
 'Schunk',
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC']),

('electrical', '36',  'Mini Pantry Items',
 NULL,
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC']),

('electrical', '37',  'Power Supply Socket JB (415V AC)',
 NULL,
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC']),

('electrical', '38',  'Speedometer',
 NULL,
 ARRAY['C1','C14'],
 ARRAY['DTC']),

('electrical', '39',  'Water Supply System',
 NULL,
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC']),

('electrical', '40',  'Lavatory Equipment',
 NULL,
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC']),

('electrical', '41',  'Automatic Power Control (APC)',
 NULL,
 ARRAY['C1','C14'],
 ARRAY['DTC']),

('electrical', '42',  'Cabling and Wiring',
 NULL,
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC']),

('electrical', '43',  'Miscellaneous (switches, sockets, indicators etc.)',
 NULL,
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC'])

ON CONFLICT (schedule_type, section_no) DO NOTHING;


-- ── MECHANICAL SECTIONS (9) ──────────────────────────────────
INSERT INTO schedule_sections (schedule_type, section_no, section_name, system_oem, eligible_coaches, eligible_types) VALUES

('mechanical', '1', 'Bogie',
 NULL,
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC']),

('mechanical', '2', 'Electro-Pneumatic Brake System',
 NULL,
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC']),

('mechanical', '3', 'Shell and Under-Frame',
 NULL,
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC']),

('mechanical', '4', 'Interior and Furnishing Items',
 NULL,
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC']),

('mechanical', '5', 'Couplers',
 NULL,
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC']),

('mechanical', '6', 'Doors',
 NULL,
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC']),

('mechanical', '7', 'Water Supply & Vacuum Bio-Toilet System',
 NULL,
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC']),

('mechanical', '8', 'Traction Gearbox',
 NULL,
 ARRAY['C2','C4','C5','C7','C8','C10','C11','C13'],
 ARRAY['MC1','MC2']),

('mechanical', '9', 'FSDS and FDSS',
 NULL,
 ARRAY['C1','C2','C3','C4','C5','C6','C7','E1','E2','C8','C9','C10','C11','C12','C13','C14'],
 ARRAY['DTC','MC1','MC2','TC','NDTC'])

ON CONFLICT (schedule_type, section_no) DO NOTHING;


-- Verify counts
SELECT schedule_type, COUNT(*) as section_count FROM schedule_sections GROUP BY schedule_type;
-- Expected: electrical=44, mechanical=9
