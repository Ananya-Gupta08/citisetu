-- MVP reference seeds only.
-- Auth-linked tables such as profiles, user_role_assignments, department_memberships,
-- community_challenges, and other user-owned records are seeded separately after
-- Supabase Auth users exist.

insert into public.cities (
    id,
    name,
    state_name,
    country_code,
    is_active
)
values
    ('10000000-0000-0000-0000-000000000001', 'Gurugram', 'Haryana', 'IN', true)
on conflict (name) do update
set
    state_name = excluded.state_name,
    country_code = excluded.country_code,
    is_active = excluded.is_active;

insert into public.localities (
    id,
    city_id,
    name,
    boundary
)
values
    ('11000000-0000-0000-0000-000000000001', '10000000-0000-0000-0000-000000000001', 'Sector 56', null),
    ('11000000-0000-0000-0000-000000000002', '10000000-0000-0000-0000-000000000001', 'Sector 57', null),
    ('11000000-0000-0000-0000-000000000003', '10000000-0000-0000-0000-000000000001', 'Sector 65', null)
on conflict (city_id, name) do update
set
    boundary = excluded.boundary;

insert into public.societies (
    id,
    city_id,
    locality_id,
    name,
    address,
    latitude,
    longitude
)
values
    (
        '12000000-0000-0000-0000-000000000001',
        '10000000-0000-0000-0000-000000000001',
        '11000000-0000-0000-0000-000000000001',
        'Palm Heights',
        'Gate 2, Palm Heights, Sector 56, Gurugram',
        28.435400,
        77.103200
    ),
    (
        '12000000-0000-0000-0000-000000000002',
        '10000000-0000-0000-0000-000000000001',
        '11000000-0000-0000-0000-000000000002',
        'Emerald Residency',
        'Block C, Emerald Residency, Sector 57, Gurugram',
        28.431900,
        77.100700
    ),
    (
        '12000000-0000-0000-0000-000000000003',
        '10000000-0000-0000-0000-000000000001',
        '11000000-0000-0000-0000-000000000003',
        'Magnolia Greens',
        'Main Boulevard, Magnolia Greens, Sector 65, Gurugram',
        28.408600,
        77.075200
    )
on conflict (city_id, name) do update
set
    locality_id = excluded.locality_id,
    address = excluded.address,
    latitude = excluded.latitude,
    longitude = excluded.longitude;

insert into public.departments (
    id,
    city_id,
    code,
    name,
    description,
    is_active
)
values
    (
        '13000000-0000-0000-0000-000000000001',
        '10000000-0000-0000-0000-000000000001',
        'ROADS',
        'Roads Department',
        'Handles potholes, damaged roads, footpaths, and general road maintenance.',
        true
    ),
    (
        '13000000-0000-0000-0000-000000000002',
        '10000000-0000-0000-0000-000000000001',
        'WATER',
        'Water Supply Department',
        'Handles water leakage, supply faults, and water distribution issues.',
        true
    ),
    (
        '13000000-0000-0000-0000-000000000003',
        '10000000-0000-0000-0000-000000000001',
        'ELECTRICITY',
        'Electricity Department',
        'Handles live wires, streetlight outages, and electrical safety issues.',
        true
    ),
    (
        '13000000-0000-0000-0000-000000000004',
        '10000000-0000-0000-0000-000000000001',
        'SANITATION',
        'Sanitation Department',
        'Handles garbage, waste clearance, and street cleanliness issues.',
        true
    ),
    (
        '13000000-0000-0000-0000-000000000005',
        '10000000-0000-0000-0000-000000000001',
        'SEWERAGE',
        'Sewerage Department',
        'Handles sewage overflow, drains, and sewage burst incidents.',
        true
    ),
    (
        '13000000-0000-0000-0000-000000000006',
        '10000000-0000-0000-0000-000000000001',
        'FIRE',
        'Fire & Hazard Response',
        'Handles fire incidents and gas-related emergency response coordination.',
        true
    ),
    (
        '13000000-0000-0000-0000-000000000007',
        '10000000-0000-0000-0000-000000000001',
        'DISASTER',
        'Disaster Management Cell',
        'Handles collapse, flooding, and city-level life-threatening incident coordination.',
        true
    )
on conflict (city_id, code) do update
set
    name = excluded.name,
    description = excluded.description,
    is_active = excluded.is_active;

insert into public.issue_categories (
    id,
    slug,
    name,
    description,
    display_order
)
values
    (
        '14000000-0000-0000-0000-000000000001',
        'roads-infrastructure',
        'Roads & Infrastructure',
        'Road condition, surface damage, pavements, and civic road hazards.',
        10
    ),
    (
        '14000000-0000-0000-0000-000000000002',
        'water-drainage',
        'Water & Drainage',
        'Water leakage, flooding, drainage failures, and sewer-connected hazards.',
        20
    ),
    (
        '14000000-0000-0000-0000-000000000003',
        'electrical-lighting',
        'Electrical & Lighting',
        'Streetlights, live electrical hazards, and transformer-related issues.',
        30
    ),
    (
        '14000000-0000-0000-0000-000000000004',
        'cleanliness-waste',
        'Cleanliness & Waste',
        'Garbage, waste collection, and public cleanliness issues.',
        40
    ),
    (
        '14000000-0000-0000-0000-000000000005',
        'public-safety-emergency',
        'Public Safety & Emergency',
        'Life-threatening hazards and emergency public safety situations.',
        50
    )
on conflict (slug) do update
set
    name = excluded.name,
    description = excluded.description,
    display_order = excluded.display_order;

insert into public.issue_types (
    id,
    category_id,
    slug,
    name,
    description,
    is_active
)
values
    (
        '15000000-0000-0000-0000-000000000001',
        '14000000-0000-0000-0000-000000000001',
        'pothole',
        'Pothole',
        'Road surface cavity causing traffic and safety problems.',
        true
    ),
    (
        '15000000-0000-0000-0000-000000000002',
        '14000000-0000-0000-0000-000000000001',
        'damaged-footpath',
        'Damaged Footpath',
        'Broken or unsafe pedestrian walkway.',
        true
    ),
    (
        '15000000-0000-0000-0000-000000000003',
        '14000000-0000-0000-0000-000000000001',
        'road-collapse',
        'Road Collapse',
        'Road subsidence or collapse that creates immediate danger.',
        true
    ),
    (
        '15000000-0000-0000-0000-000000000004',
        '14000000-0000-0000-0000-000000000002',
        'water-leakage',
        'Water Leakage',
        'Pipeline, valve, or visible water leakage.',
        true
    ),
    (
        '15000000-0000-0000-0000-000000000005',
        '14000000-0000-0000-0000-000000000002',
        'sewage-overflow',
        'Sewage Overflow',
        'Overflowing drain or sewage backup.',
        true
    ),
    (
        '15000000-0000-0000-0000-000000000006',
        '14000000-0000-0000-0000-000000000002',
        'major-sewage-burst',
        'Major Sewage Burst',
        'High-severity sewage burst affecting public health or road access.',
        true
    ),
    (
        '15000000-0000-0000-0000-000000000007',
        '14000000-0000-0000-0000-000000000002',
        'flooding',
        'Flooding',
        'Water accumulation causing public safety or access risks.',
        true
    ),
    (
        '15000000-0000-0000-0000-000000000008',
        '14000000-0000-0000-0000-000000000003',
        'live-electric-wire',
        'Live Electric Wire',
        'Exposed live electrical wire or immediate electric hazard.',
        true
    ),
    (
        '15000000-0000-0000-0000-000000000009',
        '14000000-0000-0000-0000-000000000003',
        'streetlight-outage',
        'Streetlight Outage',
        'Non-functional public streetlight.',
        true
    ),
    (
        '15000000-0000-0000-0000-000000000010',
        '14000000-0000-0000-0000-000000000003',
        'transformer-fault',
        'Transformer Fault',
        'Transformer sparking, smoke, or equipment malfunction.',
        true
    ),
    (
        '15000000-0000-0000-0000-000000000011',
        '14000000-0000-0000-0000-000000000004',
        'garbage-dumping',
        'Garbage Dumping',
        'Open garbage accumulation or dumping spot.',
        true
    ),
    (
        '15000000-0000-0000-0000-000000000012',
        '14000000-0000-0000-0000-000000000004',
        'overflowing-dustbin',
        'Overflowing Dustbin',
        'Public bin overflow requiring waste pickup.',
        true
    ),
    (
        '15000000-0000-0000-0000-000000000013',
        '14000000-0000-0000-0000-000000000004',
        'dead-animal',
        'Dead Animal',
        'Dead animal pickup and sanitation response.',
        true
    ),
    (
        '15000000-0000-0000-0000-000000000014',
        '14000000-0000-0000-0000-000000000005',
        'fire',
        'Fire',
        'Visible fire, smoke, or uncontrolled burning.',
        true
    ),
    (
        '15000000-0000-0000-0000-000000000015',
        '14000000-0000-0000-0000-000000000005',
        'gas-leakage',
        'Gas Leakage',
        'Gas smell, cylinder leak, or pipeline leakage hazard.',
        true
    ),
    (
        '15000000-0000-0000-0000-000000000016',
        '14000000-0000-0000-0000-000000000005',
        'building-collapse',
        'Building Collapse',
        'Structural collapse or imminent building failure.',
        true
    ),
    (
        '15000000-0000-0000-0000-000000000017',
        '14000000-0000-0000-0000-000000000005',
        'life-threatening-other',
        'Life-Threatening Other',
        'Critical safety hazard that does not fit a predefined type.',
        true
    )
on conflict (slug) do update
set
    category_id = excluded.category_id,
    name = excluded.name,
    description = excluded.description,
    is_active = excluded.is_active;

insert into public.routing_rules (
    id,
    city_id,
    category_id,
    issue_type_id,
    department_id,
    priority,
    is_active
)
values
    (
        '16000000-0000-0000-0000-000000000001',
        '10000000-0000-0000-0000-000000000001',
        '14000000-0000-0000-0000-000000000001',
        null,
        '13000000-0000-0000-0000-000000000001',
        100,
        true
    ),
    (
        '16000000-0000-0000-0000-000000000002',
        '10000000-0000-0000-0000-000000000001',
        '14000000-0000-0000-0000-000000000001',
        '15000000-0000-0000-0000-000000000003',
        '13000000-0000-0000-0000-000000000007',
        5,
        true
    ),
    (
        '16000000-0000-0000-0000-000000000003',
        '10000000-0000-0000-0000-000000000001',
        '14000000-0000-0000-0000-000000000002',
        null,
        '13000000-0000-0000-0000-000000000002',
        100,
        true
    ),
    (
        '16000000-0000-0000-0000-000000000004',
        '10000000-0000-0000-0000-000000000001',
        '14000000-0000-0000-0000-000000000002',
        '15000000-0000-0000-0000-000000000005',
        '13000000-0000-0000-0000-000000000005',
        15,
        true
    ),
    (
        '16000000-0000-0000-0000-000000000005',
        '10000000-0000-0000-0000-000000000001',
        '14000000-0000-0000-0000-000000000002',
        '15000000-0000-0000-0000-000000000006',
        '13000000-0000-0000-0000-000000000005',
        5,
        true
    ),
    (
        '16000000-0000-0000-0000-000000000006',
        '10000000-0000-0000-0000-000000000001',
        '14000000-0000-0000-0000-000000000002',
        '15000000-0000-0000-0000-000000000007',
        '13000000-0000-0000-0000-000000000007',
        5,
        true
    ),
    (
        '16000000-0000-0000-0000-000000000007',
        '10000000-0000-0000-0000-000000000001',
        '14000000-0000-0000-0000-000000000003',
        null,
        '13000000-0000-0000-0000-000000000003',
        100,
        true
    ),
    (
        '16000000-0000-0000-0000-000000000008',
        '10000000-0000-0000-0000-000000000001',
        '14000000-0000-0000-0000-000000000003',
        '15000000-0000-0000-0000-000000000008',
        '13000000-0000-0000-0000-000000000003',
        5,
        true
    ),
    (
        '16000000-0000-0000-0000-000000000009',
        '10000000-0000-0000-0000-000000000001',
        '14000000-0000-0000-0000-000000000004',
        null,
        '13000000-0000-0000-0000-000000000004',
        100,
        true
    ),
    (
        '16000000-0000-0000-0000-000000000010',
        '10000000-0000-0000-0000-000000000001',
        '14000000-0000-0000-0000-000000000005',
        null,
        '13000000-0000-0000-0000-000000000007',
        100,
        true
    ),
    (
        '16000000-0000-0000-0000-000000000011',
        '10000000-0000-0000-0000-000000000001',
        '14000000-0000-0000-0000-000000000005',
        '15000000-0000-0000-0000-000000000014',
        '13000000-0000-0000-0000-000000000006',
        5,
        true
    ),
    (
        '16000000-0000-0000-0000-000000000012',
        '10000000-0000-0000-0000-000000000001',
        '14000000-0000-0000-0000-000000000005',
        '15000000-0000-0000-0000-000000000015',
        '13000000-0000-0000-0000-000000000006',
        5,
        true
    ),
    (
        '16000000-0000-0000-0000-000000000013',
        '10000000-0000-0000-0000-000000000001',
        '14000000-0000-0000-0000-000000000005',
        '15000000-0000-0000-0000-000000000016',
        '13000000-0000-0000-0000-000000000007',
        5,
        true
    )
on conflict (id) do update
set
    category_id = excluded.category_id,
    issue_type_id = excluded.issue_type_id,
    department_id = excluded.department_id,
    priority = excluded.priority,
    is_active = excluded.is_active;

insert into public.sla_policies (
    id,
    city_id,
    department_id,
    severity,
    target_hours,
    warning_hours,
    escalation_hours,
    is_active
)
select
    cfg.id::uuid,
    '10000000-0000-0000-0000-000000000001'::uuid,
    cfg.department_id::uuid,
    cfg.severity::public.severity_level,
    cfg.target_hours,
    cfg.warning_hours,
    cfg.escalation_hours,
    true
from (
    values
        ('18000000-0000-0000-0000-000000000001', '13000000-0000-0000-0000-000000000001', 'low', 72, 48, 96),
        ('18000000-0000-0000-0000-000000000002', '13000000-0000-0000-0000-000000000001', 'medium', 48, 24, 72),
        ('18000000-0000-0000-0000-000000000003', '13000000-0000-0000-0000-000000000001', 'high', 24, 12, 36),
        ('18000000-0000-0000-0000-000000000004', '13000000-0000-0000-0000-000000000001', 'critical', 6, 3, 12),
        ('18000000-0000-0000-0000-000000000005', '13000000-0000-0000-0000-000000000002', 'low', 72, 48, 96),
        ('18000000-0000-0000-0000-000000000006', '13000000-0000-0000-0000-000000000002', 'medium', 48, 24, 72),
        ('18000000-0000-0000-0000-000000000007', '13000000-0000-0000-0000-000000000002', 'high', 24, 12, 36),
        ('18000000-0000-0000-0000-000000000008', '13000000-0000-0000-0000-000000000002', 'critical', 6, 3, 12),
        ('18000000-0000-0000-0000-000000000009', '13000000-0000-0000-0000-000000000003', 'low', 48, 24, 72),
        ('18000000-0000-0000-0000-000000000010', '13000000-0000-0000-0000-000000000003', 'medium', 24, 12, 36),
        ('18000000-0000-0000-0000-000000000011', '13000000-0000-0000-0000-000000000003', 'high', 8, 4, 12),
        ('18000000-0000-0000-0000-000000000012', '13000000-0000-0000-0000-000000000003', 'critical', 2, 1, 4),
        ('18000000-0000-0000-0000-000000000013', '13000000-0000-0000-0000-000000000004', 'low', 72, 48, 96),
        ('18000000-0000-0000-0000-000000000014', '13000000-0000-0000-0000-000000000004', 'medium', 48, 24, 72),
        ('18000000-0000-0000-0000-000000000015', '13000000-0000-0000-0000-000000000004', 'high', 24, 12, 36),
        ('18000000-0000-0000-0000-000000000016', '13000000-0000-0000-0000-000000000004', 'critical', 6, 3, 12),
        ('18000000-0000-0000-0000-000000000017', '13000000-0000-0000-0000-000000000005', 'low', 72, 48, 96),
        ('18000000-0000-0000-0000-000000000018', '13000000-0000-0000-0000-000000000005', 'medium', 48, 24, 72),
        ('18000000-0000-0000-0000-000000000019', '13000000-0000-0000-0000-000000000005', 'high', 24, 12, 36),
        ('18000000-0000-0000-0000-000000000020', '13000000-0000-0000-0000-000000000005', 'critical', 6, 3, 12),
        ('18000000-0000-0000-0000-000000000021', '13000000-0000-0000-0000-000000000006', 'low', 48, 24, 72),
        ('18000000-0000-0000-0000-000000000022', '13000000-0000-0000-0000-000000000006', 'medium', 24, 12, 36),
        ('18000000-0000-0000-0000-000000000023', '13000000-0000-0000-0000-000000000006', 'high', 8, 4, 12),
        ('18000000-0000-0000-0000-000000000024', '13000000-0000-0000-0000-000000000006', 'critical', 2, 1, 4),
        ('18000000-0000-0000-0000-000000000025', '13000000-0000-0000-0000-000000000007', 'low', 48, 24, 72),
        ('18000000-0000-0000-0000-000000000026', '13000000-0000-0000-0000-000000000007', 'medium', 24, 12, 36),
        ('18000000-0000-0000-0000-000000000027', '13000000-0000-0000-0000-000000000007', 'high', 8, 4, 12),
        ('18000000-0000-0000-0000-000000000028', '13000000-0000-0000-0000-000000000007', 'critical', 2, 1, 4)
) as cfg(id, department_id, severity, target_hours, warning_hours, escalation_hours)
on conflict on constraint sla_policies_city_department_severity_key do update
set
    target_hours = excluded.target_hours,
    warning_hours = excluded.warning_hours,
    escalation_hours = excluded.escalation_hours,
    is_active = excluded.is_active;

insert into public.city_emergency_contacts (
    id,
    city_id,
    department_id,
    emergency_type,
    display_name,
    phone_number,
    description,
    is_primary,
    is_active
)
values
    (
        '17000000-0000-0000-0000-000000000001',
        '10000000-0000-0000-0000-000000000001',
        '13000000-0000-0000-0000-000000000007',
        null,
        'Unified Emergency Response',
        '112',
        'Primary city-wide emergency escalation contact for any immediate public safety risk.',
        true,
        true
    ),
    (
        '17000000-0000-0000-0000-000000000002',
        '10000000-0000-0000-0000-000000000001',
        '13000000-0000-0000-0000-000000000006',
        'fire',
        'Fire Control Room',
        '101',
        'Fire response desk for visible fire, smoke, or combustion hazards.',
        false,
        true
    ),
    (
        '17000000-0000-0000-0000-000000000003',
        '10000000-0000-0000-0000-000000000001',
        '13000000-0000-0000-0000-000000000003',
        'live_electric_wire',
        'Electrical Emergency Helpline',
        '1912',
        'Electricity hazard contact for exposed wires, shocks, and street power danger.',
        false,
        true
    ),
    (
        '17000000-0000-0000-0000-000000000004',
        '10000000-0000-0000-0000-000000000001',
        '13000000-0000-0000-0000-000000000006',
        'gas_leakage',
        'Gas Emergency Helpline',
        '1906',
        'Emergency escalation for suspected gas leakage or gas odor risk.',
        false,
        true
    ),
    (
        '17000000-0000-0000-0000-000000000005',
        '10000000-0000-0000-0000-000000000001',
        '13000000-0000-0000-0000-000000000007',
        'road_collapse',
        'Disaster Control Room',
        '1077',
        'Disaster coordination contact for collapse, flooding, and other city-level emergencies.',
        false,
        true
    ),
    (
        '17000000-0000-0000-0000-000000000006',
        '10000000-0000-0000-0000-000000000001',
        '13000000-0000-0000-0000-000000000007',
        'building_collapse',
        'Disaster Control Room',
        '1077',
        'Disaster coordination contact for collapse, flooding, and other city-level emergencies.',
        false,
        true
    ),
    (
        '17000000-0000-0000-0000-000000000007',
        '10000000-0000-0000-0000-000000000001',
        '13000000-0000-0000-0000-000000000007',
        'flooding',
        'Disaster Control Room',
        '1077',
        'Disaster coordination contact for collapse, flooding, and other city-level emergencies.',
        false,
        true
    ),
    (
        '17000000-0000-0000-0000-000000000008',
        '10000000-0000-0000-0000-000000000001',
        '13000000-0000-0000-0000-000000000005',
        'major_sewage_burst',
        'Integrated Civic Emergency Desk',
        '112',
        'Emergency escalation for sewage bursts that create immediate public health or access risk.',
        false,
        true
    ),
    (
        '17000000-0000-0000-0000-000000000009',
        '10000000-0000-0000-0000-000000000001',
        '13000000-0000-0000-0000-000000000007',
        'life_threatening_other',
        'Unified Emergency Response',
        '112',
        'Fallback emergency response contact for any other life-threatening civic hazard.',
        false,
        true
    )
on conflict (id) do update
set
    department_id = excluded.department_id,
    emergency_type = excluded.emergency_type,
    display_name = excluded.display_name,
    phone_number = excluded.phone_number,
    description = excluded.description,
    is_primary = excluded.is_primary,
    is_active = excluded.is_active;
