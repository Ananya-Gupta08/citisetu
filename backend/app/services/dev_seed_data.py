from typing import Any
from uuid import UUID

from app.core.security import AuthPrincipal
from app.db.repositories.auth import ActorContext
from app.schemas.auth import AuthDepartmentMembership, AuthMeData, AuthRoleAssignment, CityRef, SocietyRef
from app.schemas.emergency import EmergencyContactItem
from app.schemas.master import CategoryItem, CityItem, DepartmentItem, IssueTypeItem, LocalityItem, SocietyItem

CITY_ID = UUID("10000000-0000-0000-0000-000000000001")
DEFAULT_DEPARTMENT_ID = UUID("13000000-0000-0000-0000-000000000001")
DEPARTMENT_FIRE_ID = UUID("13000000-0000-0000-0000-000000000006")
DEPARTMENT_DISASTER_ID = UUID("13000000-0000-0000-0000-000000000007")
DEMO_ADMIN_USER_ID = UUID("33333333-3333-3333-3333-333333333333")
DEMO_DEPARTMENT_USER_ID = UUID("44444444-4444-4444-4444-444444444444")
DEMO_DEPARTMENT_HEAD_USER_ID = UUID("55555555-5555-5555-5555-555555555555")

_CITIES = [
    CityItem(
        id="10000000-0000-0000-0000-000000000001",
        name="Gurugram",
        stateName="Haryana",
        countryCode="IN",
    ),
]

_LOCALITIES = [
    LocalityItem(id="11000000-0000-0000-0000-000000000001", cityId="10000000-0000-0000-0000-000000000001", name="Sector 56"),
    LocalityItem(id="11000000-0000-0000-0000-000000000002", cityId="10000000-0000-0000-0000-000000000001", name="Sector 57"),
    LocalityItem(id="11000000-0000-0000-0000-000000000003", cityId="10000000-0000-0000-0000-000000000001", name="Sector 65"),
]

_SOCIETIES = [
    SocietyItem(
        id="12000000-0000-0000-0000-000000000001",
        cityId="10000000-0000-0000-0000-000000000001",
        localityId="11000000-0000-0000-0000-000000000001",
        name="Palm Heights",
        address="Gate 2, Palm Heights, Sector 56, Gurugram",
        latitude="28.435400",
        longitude="77.103200",
    ),
    SocietyItem(
        id="12000000-0000-0000-0000-000000000002",
        cityId="10000000-0000-0000-0000-000000000001",
        localityId="11000000-0000-0000-0000-000000000002",
        name="Emerald Residency",
        address="Block C, Emerald Residency, Sector 57, Gurugram",
        latitude="28.431900",
        longitude="77.100700",
    ),
    SocietyItem(
        id="12000000-0000-0000-0000-000000000003",
        cityId="10000000-0000-0000-0000-000000000001",
        localityId="11000000-0000-0000-0000-000000000003",
        name="Magnolia Greens",
        address="Main Boulevard, Magnolia Greens, Sector 65, Gurugram",
        latitude="28.408600",
        longitude="77.075200",
    ),
]

_DEPARTMENTS = [
    DepartmentItem(
        id="13000000-0000-0000-0000-000000000001",
        cityId="10000000-0000-0000-0000-000000000001",
        code="ROADS",
        name="Roads Department",
        description="Handles potholes, damaged roads, footpaths, and general road maintenance.",
    ),
    DepartmentItem(
        id="13000000-0000-0000-0000-000000000002",
        cityId="10000000-0000-0000-0000-000000000001",
        code="WATER",
        name="Water Supply Department",
        description="Handles water leakage, supply faults, and water distribution issues.",
    ),
    DepartmentItem(
        id="13000000-0000-0000-0000-000000000003",
        cityId="10000000-0000-0000-0000-000000000001",
        code="ELECTRICITY",
        name="Electricity Department",
        description="Handles live wires, streetlight outages, and electrical safety issues.",
    ),
    DepartmentItem(
        id="13000000-0000-0000-0000-000000000004",
        cityId="10000000-0000-0000-0000-000000000001",
        code="SANITATION",
        name="Sanitation Department",
        description="Handles garbage, waste clearance, and street cleanliness issues.",
    ),
    DepartmentItem(
        id="13000000-0000-0000-0000-000000000005",
        cityId="10000000-0000-0000-0000-000000000001",
        code="SEWERAGE",
        name="Sewerage Department",
        description="Handles sewage overflow, drains, and sewage burst incidents.",
    ),
    DepartmentItem(
        id="13000000-0000-0000-0000-000000000006",
        cityId="10000000-0000-0000-0000-000000000001",
        code="FIRE",
        name="Fire & Hazard Response",
        description="Handles fire incidents and gas-related emergency response coordination.",
    ),
    DepartmentItem(
        id="13000000-0000-0000-0000-000000000007",
        cityId="10000000-0000-0000-0000-000000000001",
        code="DISASTER",
        name="Disaster Management Cell",
        description="Handles collapse, flooding, and city-level life-threatening incident coordination.",
    ),
]

_CATEGORIES = [
    CategoryItem(
        id="14000000-0000-0000-0000-000000000001",
        slug="roads-infrastructure",
        name="Roads & Infrastructure",
        description="Road condition, surface damage, pavements, and civic road hazards.",
        displayOrder=10,
    ),
    CategoryItem(
        id="14000000-0000-0000-0000-000000000002",
        slug="water-drainage",
        name="Water & Drainage",
        description="Water leakage, flooding, drainage failures, and sewer-connected hazards.",
        displayOrder=20,
    ),
    CategoryItem(
        id="14000000-0000-0000-0000-000000000003",
        slug="electrical-lighting",
        name="Electrical & Lighting",
        description="Streetlights, live electrical hazards, and transformer-related issues.",
        displayOrder=30,
    ),
    CategoryItem(
        id="14000000-0000-0000-0000-000000000004",
        slug="cleanliness-waste",
        name="Cleanliness & Waste",
        description="Garbage, waste collection, and public cleanliness issues.",
        displayOrder=40,
    ),
    CategoryItem(
        id="14000000-0000-0000-0000-000000000005",
        slug="public-safety-emergency",
        name="Public Safety & Emergency",
        description="Life-threatening hazards and emergency public safety situations.",
        displayOrder=50,
    ),
]

_ISSUE_TYPES = [
    IssueTypeItem(id="15000000-0000-0000-0000-000000000001", categoryId="14000000-0000-0000-0000-000000000001", slug="pothole", name="Pothole", description="Road surface cavity causing traffic and safety problems.", isActive=True),
    IssueTypeItem(id="15000000-0000-0000-0000-000000000002", categoryId="14000000-0000-0000-0000-000000000001", slug="damaged-footpath", name="Damaged Footpath", description="Broken or unsafe pedestrian walkway.", isActive=True),
    IssueTypeItem(id="15000000-0000-0000-0000-000000000003", categoryId="14000000-0000-0000-0000-000000000001", slug="road-collapse", name="Road Collapse", description="Road subsidence or collapse that creates immediate danger.", isActive=True),
    IssueTypeItem(id="15000000-0000-0000-0000-000000000004", categoryId="14000000-0000-0000-0000-000000000002", slug="water-leakage", name="Water Leakage", description="Pipeline, valve, or visible water leakage.", isActive=True),
    IssueTypeItem(id="15000000-0000-0000-0000-000000000005", categoryId="14000000-0000-0000-0000-000000000002", slug="sewage-overflow", name="Sewage Overflow", description="Overflowing drain or sewage backup.", isActive=True),
    IssueTypeItem(id="15000000-0000-0000-0000-000000000006", categoryId="14000000-0000-0000-0000-000000000002", slug="major-sewage-burst", name="Major Sewage Burst", description="High-severity sewage burst affecting public health or road access.", isActive=True),
    IssueTypeItem(id="15000000-0000-0000-0000-000000000007", categoryId="14000000-0000-0000-0000-000000000002", slug="flooding", name="Flooding", description="Water accumulation causing public safety or access risks.", isActive=True),
    IssueTypeItem(id="15000000-0000-0000-0000-000000000008", categoryId="14000000-0000-0000-0000-000000000003", slug="live-electric-wire", name="Live Electric Wire", description="Exposed live electrical wire or immediate electric hazard.", isActive=True),
    IssueTypeItem(id="15000000-0000-0000-0000-000000000009", categoryId="14000000-0000-0000-0000-000000000003", slug="streetlight-outage", name="Streetlight Outage", description="Non-functional public streetlight.", isActive=True),
    IssueTypeItem(id="15000000-0000-0000-0000-000000000010", categoryId="14000000-0000-0000-0000-000000000003", slug="transformer-fault", name="Transformer Fault", description="Transformer sparking, smoke, or equipment malfunction.", isActive=True),
    IssueTypeItem(id="15000000-0000-0000-0000-000000000011", categoryId="14000000-0000-0000-0000-000000000004", slug="garbage-dumping", name="Garbage Dumping", description="Open garbage accumulation or dumping spot.", isActive=True),
    IssueTypeItem(id="15000000-0000-0000-0000-000000000012", categoryId="14000000-0000-0000-0000-000000000004", slug="overflowing-dustbin", name="Overflowing Dustbin", description="Public bin overflow requiring waste pickup.", isActive=True),
    IssueTypeItem(id="15000000-0000-0000-0000-000000000013", categoryId="14000000-0000-0000-0000-000000000004", slug="dead-animal", name="Dead Animal", description="Dead animal pickup and sanitation response.", isActive=True),
    IssueTypeItem(id="15000000-0000-0000-0000-000000000014", categoryId="14000000-0000-0000-0000-000000000005", slug="fire", name="Fire", description="Visible fire, smoke, or uncontrolled burning.", isActive=True),
    IssueTypeItem(id="15000000-0000-0000-0000-000000000015", categoryId="14000000-0000-0000-0000-000000000005", slug="gas-leakage", name="Gas Leakage", description="Gas smell, cylinder leak, or pipeline leakage hazard.", isActive=True),
    IssueTypeItem(id="15000000-0000-0000-0000-000000000016", categoryId="14000000-0000-0000-0000-000000000005", slug="building-collapse", name="Building Collapse", description="Structural collapse or imminent building failure.", isActive=True),
    IssueTypeItem(id="15000000-0000-0000-0000-000000000017", categoryId="14000000-0000-0000-0000-000000000005", slug="life-threatening-other", name="Life-Threatening Other", description="Critical safety hazard that does not fit a predefined type.", isActive=True),
]

_EMERGENCY_CONTACTS = [
    EmergencyContactItem(displayName="Unified Emergency Response", phoneNumber="112", emergencyType=None, description="Primary city-wide emergency escalation contact for any immediate public safety risk."),
    EmergencyContactItem(displayName="Fire Control Room", phoneNumber="101", emergencyType="fire", description="Fire response desk for visible fire, smoke, or combustion hazards."),
    EmergencyContactItem(displayName="Electrical Emergency Helpline", phoneNumber="1912", emergencyType="live_electric_wire", description="Electricity hazard contact for exposed wires, shocks, and street power danger."),
    EmergencyContactItem(displayName="Gas Emergency Helpline", phoneNumber="1906", emergencyType="gas_leakage", description="Emergency escalation for suspected gas leakage or gas odor risk."),
    EmergencyContactItem(displayName="Disaster Control Room", phoneNumber="1077", emergencyType="road_collapse", description="Disaster coordination contact for collapse, flooding, and other city-level emergencies."),
    EmergencyContactItem(displayName="Disaster Control Room", phoneNumber="1077", emergencyType="building_collapse", description="Disaster coordination contact for collapse, flooding, and other city-level emergencies."),
    EmergencyContactItem(displayName="Disaster Control Room", phoneNumber="1077", emergencyType="flooding", description="Disaster coordination contact for collapse, flooding, and other city-level emergencies."),
    EmergencyContactItem(displayName="Integrated Civic Emergency Desk", phoneNumber="112", emergencyType="major_sewage_burst", description="Emergency escalation for sewage bursts that create immediate public health or access risk."),
    EmergencyContactItem(displayName="Unified Emergency Response", phoneNumber="112", emergencyType="life_threatening_other", description="Fallback emergency response contact for any other life-threatening civic hazard."),
]


def get_fallback_cities() -> list[CityItem]:
    return list(_CITIES)


def get_fallback_localities(city_id: UUID) -> list[LocalityItem]:
    return [item for item in _LOCALITIES if item.cityId == city_id]


def get_fallback_societies(city_id: UUID, locality_id: UUID | None = None) -> list[SocietyItem]:
    return [
        item
        for item in _SOCIETIES
        if item.cityId == city_id and (locality_id is None or item.localityId == locality_id)
    ]


def get_fallback_departments(city_id: UUID) -> list[DepartmentItem]:
    return [item for item in _DEPARTMENTS if item.cityId == city_id]


def get_fallback_categories() -> list[CategoryItem]:
    return list(_CATEGORIES)


def get_fallback_issue_types(category_id: UUID | None = None) -> list[IssueTypeItem]:
    return [item for item in _ISSUE_TYPES if category_id is None or item.categoryId == category_id]


def get_fallback_emergency_contacts(city_id: UUID) -> list[EmergencyContactItem]:
    return list(_EMERGENCY_CONTACTS) if any(city.id == city_id for city in _CITIES) else []


def get_fallback_city_ref(city_id: UUID | None = None) -> CityRef:
    city = next((item for item in _CITIES if item.id == city_id), _CITIES[0])
    return CityRef(id=city.id, name=city.name)


def get_fallback_society_ref(city_id: UUID, society_id: UUID | None = None) -> SocietyRef | None:
    if society_id is None:
        return None
    society = next((item for item in _SOCIETIES if item.id == society_id and item.cityId == city_id), None)
    if society is None:
        return None
    return SocietyRef(id=society.id, name=society.name)


def build_fallback_auth_me(principal: AuthPrincipal) -> AuthMeData:
    claims = principal.claims or {}
    user_metadata = claims.get("user_metadata") if isinstance(claims.get("user_metadata"), dict) else {}
    app_metadata = claims.get("app_metadata") if isinstance(claims.get("app_metadata"), dict) else {}

    city_id = _parse_uuid(user_metadata.get("city_id")) or CITY_ID
    society_id = _parse_uuid(user_metadata.get("society_id"))
    default_full_name = "Demo Citizen"
    if principal.user_id == DEMO_ADMIN_USER_ID:
        default_full_name = "Demo Admin"
    elif principal.user_id == DEMO_DEPARTMENT_USER_ID:
        default_full_name = "Roads Officer"
    elif principal.user_id == DEMO_DEPARTMENT_HEAD_USER_ID:
        default_full_name = "Roads Head"
    full_name = _coerce_string(user_metadata.get("full_name")) or default_full_name
    email = _coerce_string(claims.get("email")) or f"debug+{principal.user_id}@citysetu.local"
    phone = _coerce_string(user_metadata.get("phone"))

    primary_role = _infer_primary_role(principal, app_metadata)
    declared_roles = app_metadata.get("roles")
    if isinstance(declared_roles, list) and declared_roles:
        for role in declared_roles:
            if isinstance(role, str) and role:
                primary_role = role
                break
    memberships = _build_department_memberships(primary_role)
    roles = [
        AuthRoleAssignment(
            role="admin" if primary_role == "admin" else primary_role,
            scopeType="city",
            scopeId=city_id,
        )
    ]
    if memberships:
        roles.append(
            AuthRoleAssignment(
                role=primary_role,
                scopeType="department",
                scopeId=UUID(memberships[0].departmentId),
            )
        )

    return AuthMeData(
        id=principal.user_id,
        fullName=full_name,
        email=email,
        phone=phone,
        city=get_fallback_city_ref(city_id),
        society=get_fallback_society_ref(city_id, society_id),
        primaryRole=primary_role,
        roles=roles,
        departmentMemberships=memberships,
    )


def build_fallback_actor_context(principal: AuthPrincipal) -> ActorContext:
    profile = build_fallback_auth_me(principal)
    department_memberships = profile.departmentMemberships
    department_ids = [membership.departmentId for membership in department_memberships]
    department_head_ids = [
        membership.departmentId
        for membership in department_memberships
        if membership.membershipRole == "department_head"
    ]
    return ActorContext(
        user_id=principal.user_id,
        full_name=profile.fullName,
        email=profile.email,
        city_id=UUID(str(profile.city.id)),
        city_name=profile.city.name,
        society_id=UUID(str(profile.society.id)) if profile.society else None,
        is_admin=profile.primaryRole == "admin",
        role_codes=tuple(role.role for role in profile.roles),
        department_ids=tuple(department_ids),
        department_head_ids=tuple(department_head_ids),
    )


def _coerce_string(value: Any) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def _parse_uuid(value: Any) -> UUID | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return UUID(value)
    except ValueError:
        return None


def _infer_primary_role(principal: AuthPrincipal, app_metadata: dict[str, Any]) -> str:
    if isinstance(app_metadata.get("primary_role"), str) and app_metadata["primary_role"]:
        return app_metadata["primary_role"]
    if principal.user_id == DEMO_ADMIN_USER_ID:
        return "admin"
    if principal.user_id == DEMO_DEPARTMENT_HEAD_USER_ID:
        return "department_head"
    if principal.user_id == DEMO_DEPARTMENT_USER_ID:
        return "department_officer"
    return "citizen"


def _build_department_memberships(primary_role: str):
    if primary_role not in {"department_officer", "department_head"}:
        return []
    membership_role = "department_head" if primary_role == "department_head" else "department_officer"
    return [
        AuthDepartmentMembership(
            departmentId=DEFAULT_DEPARTMENT_ID,
            departmentName="Roads Department",
            membershipRole=membership_role,
            designation="Control Room",
        )
    ]
