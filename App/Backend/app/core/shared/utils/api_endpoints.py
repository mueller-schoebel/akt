"""API Endpoint Path Definitions - Definitions only, no business logic."""

HEALTH_CHECK: str = "/api"

AUTH_REGISTER: str = "/api/auth/register"
AUTH_LOGIN: str = "/api/auth/login"
AUTH_REFRESH: str = "/api/auth/refresh"
AUTH_LOGOUT: str = "/api/auth/logout"
AUTH_PROFILE: str = "/api/auth/profile"
AUTH_PROFILE_UPDATE: str = "/api/auth/profile"
AUTH_USERS_LIST: str = "/api/auth/users"

CUSTOMERS_LIST: str = "/api/customers"
CUSTOMERS_CREATE: str = "/api/customers"
CUSTOMERS_RETRIEVE: str = "/api/customers/{id}"
CUSTOMERS_UPDATE: str = "/api/customers/{id}"
CUSTOMERS_DELETE: str = "/api/customers/{id}"
CUSTOMERS_WINNING_NUMBERS_CREATE: str = "/api/customers/{customerId}/winning-numbers"
CUSTOMERS_WINNING_NUMBERS_DELETE: str = (
    "/api/customers/winning-numbers/{winningNumberId}"
)
CUSTOMERS_WINNING_NUMBERS_BY_YEAR: str = "/api/customers/winning-numbers/year/{year}"
CUSTOMERS_WINNING_NUMBERS_SEARCH: str = "/api/customers/winning-numbers/search"
CUSTOMERS_WINNING_NUMBERS_CHECK: str = "/api/customers/{customerId}/winning-numbers"

DONATORS_LIST: str = "/api/donators"
DONATORS_CREATE: str = "/api/donators"
DONATORS_RETRIEVE: str = "/api/donators/{id}"
DONATORS_UPDATE: str = "/api/donators/{id}"
DONATORS_DELETE: str = "/api/donators/{id}"

ITEMS_LIST: str = "/api/items"
ITEMS_CREATE: str = "/api/items"
ITEMS_RETRIEVE: str = "/api/items/{id}"
ITEMS_UPDATE: str = "/api/items/{id}"
ITEMS_DELETE: str = "/api/items/{id}"
ITEMS_BLOCKS_CREATE: str = "/api/items/{itemId}/blocks"
ITEMS_BLOCKS_DELETE: str = "/api/items/blocks/{assignmentId}"
ITEMS_BY_DONATOR: str = "/api/items/donator/{donatorId}"

BLOCKS_LIST: str = "/api/blocks"
BLOCKS_CREATE: str = "/api/blocks"
BLOCKS_RETRIEVE: str = "/api/blocks/{id}"
BLOCKS_UPDATE: str = "/api/blocks/{id}"
BLOCKS_DELETE: str = "/api/blocks/{id}"

YEAR_CURRENT: str = "/api/year"
YEAR_SET_CURRENT: str = "/api/year"

YEAR_METADATA_RETRIEVE: str = "/api/years/{year}/metadata"
YEAR_METADATA_CREATE: str = "/api/years/{year}/metadata"
YEAR_METADATA_UPDATE: str = "/api/years/{year}/metadata"
YEAR_METADATA_DELETE: str = "/api/years/{year}/metadata"

DRAWS_EXECUTE: str = "/api/draws/{year}"
DRAWS_LATEST: str = "/api/draws/{year}/latest"
DRAWS_ALL: str = "/api/draws/{year}/all"
DRAWS_BY_ID: str = "/api/draws/id/{drawId}"

DRAW_ASSIGNMENTS_UPDATE: str = "/api/draw-assignments/{assignmentId}"

DELIVERY_METHODS_LIST: str = "/api/delivery-methods/{year}"
DELIVERY_METHODS_CREATE_CUSTOM: str = "/api/delivery-methods/{year}/custom"
DELIVERY_METHODS_DELETE_CUSTOM: str = "/api/delivery-methods/custom/{methodId}"

EXPORTS_DRAWS: str = "/api/exports/draws/{year}"

GET_ENDPOINTS: list[str] = [
    HEALTH_CHECK,
    AUTH_PROFILE,
    AUTH_USERS_LIST,
    CUSTOMERS_LIST,
    CUSTOMERS_RETRIEVE,
    CUSTOMERS_WINNING_NUMBERS_BY_YEAR,
    CUSTOMERS_WINNING_NUMBERS_SEARCH,
    CUSTOMERS_WINNING_NUMBERS_CHECK,
    DONATORS_LIST,
    DONATORS_RETRIEVE,
    ITEMS_LIST,
    ITEMS_RETRIEVE,
    ITEMS_BY_DONATOR,
    BLOCKS_LIST,
    BLOCKS_RETRIEVE,
    YEAR_CURRENT,
    YEAR_METADATA_RETRIEVE,
    DRAWS_LATEST,
    DRAWS_ALL,
    DRAWS_BY_ID,
    DELIVERY_METHODS_LIST,
    EXPORTS_DRAWS,
]

POST_ENDPOINTS: list[str] = [
    AUTH_REGISTER,
    AUTH_LOGIN,
    AUTH_REFRESH,
    CUSTOMERS_CREATE,
    CUSTOMERS_WINNING_NUMBERS_CREATE,
    DONATORS_CREATE,
    ITEMS_CREATE,
    ITEMS_BLOCKS_CREATE,
    BLOCKS_CREATE,
    YEAR_SET_CURRENT,
    YEAR_METADATA_CREATE,
    DRAWS_EXECUTE,
    DELIVERY_METHODS_CREATE_CUSTOM,
]

PUT_ENDPOINTS: list[str] = [
    AUTH_PROFILE_UPDATE,
    CUSTOMERS_UPDATE,
    DONATORS_UPDATE,
    ITEMS_UPDATE,
    BLOCKS_UPDATE,
    YEAR_METADATA_UPDATE,
]

PATCH_ENDPOINTS: list[str] = [DRAW_ASSIGNMENTS_UPDATE]

DELETE_ENDPOINTS: list[str] = [
    AUTH_LOGOUT,
    CUSTOMERS_DELETE,
    CUSTOMERS_WINNING_NUMBERS_DELETE,
    DONATORS_DELETE,
    ITEMS_DELETE,
    ITEMS_BLOCKS_DELETE,
    BLOCKS_DELETE,
    YEAR_METADATA_DELETE,
    DELIVERY_METHODS_DELETE_CUSTOM,
]
