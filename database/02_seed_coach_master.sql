-- ============================================================
-- VB20176 — Coach Master Seed (16 coaches)
-- Run AFTER 01_schema.sql
-- ============================================================

INSERT INTO coach_master (coach_no, coach_type, six_digit_no, position_no, has_pantograph, notes) VALUES
('C1',  'DTC',  '233002', 1,  FALSE, 'Driver Trailer Coach — Cab end 1 (AGC side)'),
('C2',  'MC1',  '233006', 2,  FALSE, 'Motor Coach 1'),
('C3',  'TC',   '233014', 3,  TRUE,  'Transformer Coach — has Faiveley LX 2600-VB pantograph'),
('C4',  'MC2',  '233010', 4,  FALSE, 'Motor Coach 2'),
('C5',  'MC1',  '233007', 5,  FALSE, 'Motor Coach 1'),
('C6',  'TC',   '233016', 6,  TRUE,  'Transformer Coach — has Faiveley LX 2600-VB pantograph'),
('C7',  'MC2',  '233011', 7,  FALSE, 'Motor Coach 2'),
('E1',  'NDTC', '233004', 8,  FALSE, 'Non-Driver Trailer Coach — middle of rake'),
('E2',  'DTC',  '233005', 9,  FALSE, 'Driver Trailer Coach — NOTE: E2 not C15/C16'),
('C8',  'MC1',  '233012', 10, FALSE, 'Motor Coach 1'),
('C9',  'TC',   '233015', 11, TRUE,  'Transformer Coach — has Faiveley LX 2600-VB pantograph'),
('C10', 'MC2',  '233008', 12, FALSE, 'Motor Coach 2'),
('C11', 'MC1',  '233013', 13, FALSE, 'Motor Coach 1'),
('C12', 'TC',   '233017', 14, TRUE,  'Transformer Coach — has Faiveley LX 2600-VB pantograph'),
('C13', 'MC2',  '233009', 15, FALSE, 'Motor Coach 2'),
('C14', 'NDTC', '233003', 16, FALSE, 'Non-Driver Trailer Coach — Cab end 2')
ON CONFLICT (coach_no) DO NOTHING;


-- Initialize coach_progress for all 16 coaches (zero values — will be updated by seed script)
INSERT INTO coach_progress (coach_no, total_activities, completed, pending, flagged, completion_pct)
SELECT coach_no, 0, 0, 0, 0, 0.00 FROM coach_master
ON CONFLICT (coach_no) DO NOTHING;


-- Verify
SELECT coach_no, coach_type, six_digit_no, has_pantograph FROM coach_master ORDER BY position_no;
