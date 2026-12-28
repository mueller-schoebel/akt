# Projektpraktikum – erstellte und angepasste Komponenten

Übersicht aller Komponenten, die im Rahmen des Projektpraktikums (Customer PWA) **neu erstellt** oder **angepasst** wurden.

**Grundlage:** Git-Historie ab `641f5722` (28.07.2026, erstes PWA-Scaffold) bis `8ac63749`. Gezählt sind Commits mit Scope `pwa`/`pwa-backend` oder einem `HAP-*`-Ticket sowie die DSGVO-Maßnahmen, die in die PP-Branches gemergt wurden. Dateien unter `ProjectPraktikum/` (Wireframes, Prozessdoku) sind nicht enthalten. Tests (`*_test.py`, `*.test.tsx`) liegen neben den jeweiligen Komponenten und sind nicht einzeln aufgeführt.

```mermaid
flowchart LR
    classDef neu fill:#d4edda,stroke:#2e7d32,color:#1b5e20
    classDef mod fill:#fff3cd,stroke:#b8860b,color:#5d4200
    classDef grp fill:none,stroke:#888,stroke-dasharray:4 3

    subgraph LEG["Legende"]
        direction TB
        L1["neu erstellt"]:::neu
        L2["angepasst"]:::mod
    end

    %% =====================================================================
    subgraph PWA["App/CustomerPWA – Kunden-App (komplett neu)"]
        direction TB

        subgraph PWA_SCR["screens/"]
            direction TB
            S_LAND["LandingScreen<br/>+ OrgLookupForm"]:::neu
            S_CAL["PublicCalendarScreen<br/>+ DoorGrid · DoorTile · TodayDoor<br/>+ WatchedNumberForm · WatchedNumberTicket"]:::neu
            S_AUTH["LoginScreen · RegisterScreen"]:::neu
            S_CLAIM["ClaimScanScreen · ClaimScreen"]:::neu
            S_PRIZE["MyPrizesScreen<br/>+ AssignmentCard · PendingChangeNotice<br/>+ PushNotificationBanner · useMyPrizes"]:::neu
            S_KONTO["KontoScreen<br/>+ ProfileCard · ContactForm<br/>+ DeliveryPreference · NotificationSettings<br/>+ DangerZone"]:::neu
            S_LEGAL["LegalScreen<br/>(Impressum / Datenschutz)"]:::neu
        end

        subgraph PWA_CMP["components/"]
            direction TB
            C_LAYOUT["AppHeader · BottomNav · PageContainer<br/>ScreenTitle · Section · LegalFooter"]:::neu
            C_UI["Button · Card · FormField · Modal<br/>LoadingAnimation"]:::neu
            C_ORG["OrgSwitcher"]:::neu
            C_QR["QrScanner"]:::neu
        end

        subgraph PWA_HOOK["hooks/"]
            direction TB
            H_ALL["useAuthToken · useContactForm<br/>usePushNotifications · useQrScanner<br/>useWatchedNumbers"]:::neu
        end

        subgraph PWA_SVC["services/"]
            direction TB
            SV_ACC["customerAccountService · authLogoutService<br/>accountDeletionService · contactService"]:::neu
            SV_PRIZE["myPrizesService · deliveryPreferenceService<br/>myOrganizationsService"]:::neu
            SV_PUB["publicCalendarService · organizationService"]:::neu
            SV_PUSH["pushSubscriptionService<br/>notificationPreferencesService"]:::neu
        end

        subgraph PWA_UTIL["utils/ · shared/ · i18n/"]
            direction TB
            U_AUTH["authSession · authorizedFetch<br/>getTokenExpiry · getSafeRedirectPath"]:::neu
            U_ORG["getOrgSlugFromPath · replaceOrgSlugInPath"]:::neu
            U_QR["createQrDecoder · parseClaimQrPayload<br/>isValidWinningNumber"]:::neu
            U_MISC["Design-Tokens · Fonts · i18n de/en<br/>Service Worker / Manifest"]:::neu
        end

        PWA_INFRA["Dockerfile · nginx.conf (CSP)<br/>Vite/PWA-Config · Playwright-E2E"]:::neu
    end

    %% =====================================================================
    subgraph BE["App/Backend"]
        direction TB

        subgraph BE_PORTAL["features/customer_portal (komplett neu)"]
            direction TB
            P_API["api/routes.py<br/>/status · /calendar · /organization<br/>/calendar-clock · /delivery-methods · /vapid-public-key"]:::neu
            P_API2["api/account_delivery_routes.py<br/>api/admin_routes.py (Demo-Kalenderuhr)"]:::neu
            P_DOM1["public_calendar_service<br/>public_organization_service"]:::neu
            P_DOM2["portal_assignment_service · portal_assignment_access<br/>portal_assignment_change_validator<br/>portal_change_request_service"]:::neu
            P_DOM3["cross_org_assignment_service<br/>delivery_preference_service<br/>contact_self_service"]:::neu
            P_DOM4["demo_calendar_clock_service<br/>demo_calendar_override_model"]:::neu
        end

        subgraph BE_ACC["features/membership/customer_account (neu)"]
            direction TB
            A_API["api: routes (register/login/claim)<br/>organizations · cross_org_assignments<br/>delivery_preference · notification_preferences<br/>push · contact · account_deletion<br/>logout · dsar"]:::neu
            A_DOM["domain: CustomerAccount-Model · services<br/>claim_service · notification_preference_service<br/>push_subscription_model/-service<br/>customer_account_deletion_service<br/>data_subject_access_service"]:::neu
        end

        subgraph BE_DRAW["features/tombola/draw"]
            direction TB
            D_NEW["draw_assignment_service · -builder · -display<br/>notification_trigger_service · push_sender<br/>notification_log_model · pii_retention_service"]:::neu
            D_MOD["draw_service · draw_assignment_model<br/>(address_snapshot, pending_change_request)<br/>api/draw_assignment_routes"]:::mod
        end

        subgraph BE_EXP["features/tombola/export"]
            direction TB
            E_NEW["qr_image · claim_url"]:::neu
            E_MOD["export services · export_generators<br/>api/routes (Druckerei-Export, QR)"]:::mod
        end

        subgraph BE_MEM["features/membership (Bestand)"]
            direction TB
            M_ORG_NEW["organization: dashboard_routes<br/>dashboard_api_models · org_analytics_service<br/>platform_analytics_service"]:::neu
            M_ORG_MOD["organization: organization_model (pwa_enabled)<br/>organization_service · demo_org_service · api"]:::mod
            M_CUST_NEW["customer: winning_number_bulk_generation_service<br/>winning_number_ticket_routes"]:::neu
            M_CUST_MOD["customer: Customer-Model<br/>(portal_account_id, claim_secret,<br/>preferred_delivery_method, notifications)<br/>api_models · routes · winning_number_service"]:::mod
            M_AUTH["auth: auth_service<br/>(Token-Revocation, Rate-Limit)"]:::mod
            M_YEAR["tombola/year: delivery_method_model"]:::mod
        end

        subgraph BE_CORE["core/"]
            direction TB
            CO_NEW["shared/calendar_clock · utils/customer_account_auth<br/>utils/vapid · jobs/notification_trigger<br/>jobs/pii_retention"]:::neu
            CO_MOD["config/config · app_factory_helpers<br/>db/org_context · utils/auth · app/__init__"]:::mod
        end

        MIG["migrations: 14 neue Revisionen + 1 Merge<br/>customer_account · account_org_link · portal_account_id<br/>claim_secret · pwa_enabled · push_subscription<br/>notification_log · demo_calendar_override · …"]:::neu
        BE_SCRIPTS["scripts: seed · check_architecture_boundaries<br/>check_error_code_translations · app_e2e(_pwa)<br/>requirements · pyproject · mypy.ini · messages.po"]:::mod
    end

    %% =====================================================================
    subgraph FE["App/Frontend – Admin-Center"]
        direction TB
        F_DASH["DashboardScreen<br/>+ RegistrationBreakdownChart · FulfillmentBreakdownChart<br/>+ DeliveryMethodBreakdownChart · PendingRequestsCard"]:::neu
        F_CLOCK["DemoCalendarClockScreen"]:::neu
        F_DRAW_NEW["DrawResults: PendingChangeActions<br/>PendingChangeRequestsAlert · PendingChangeSummary<br/>usePendingChangeHandlers · getPendingChangeColumn"]:::neu
        F_DRAW_MOD["DrawResults · DrawResultsFilters<br/>useDrawAssignmentsFilter · useLatestDraw"]:::mod
        F_TICKET["CustomerManagementScreen: TicketList<br/>+ TicketListToolbar · TicketQrModal · BulkGenerateModal"]:::neu
        F_SA_NEW["SuperAdmin: PlatformStatsPanel"]:::neu
        F_SA_MOD["SuperAdminScreen · OrganizationList<br/>(PWA-Feature-Flag-Toggle)"]:::mod
        F_LEGAL["components/LegalFooter"]:::neu
        F_SHARED_NEW["services: dashboardService · calendarClockService<br/>types/dashboard"]:::neu
        F_SHARED_MOD["EntityList · App/tabItems · MainContent<br/>drawService · organizationService · constants/api<br/>types · eventBus · i18n shared.de/en"]:::mod
    end

    %% =====================================================================
    subgraph OPS["Infrastruktur & Doku"]
        direction TB
        O_INFRA["docker-compose · Makefile · package.json (Workspace)<br/>.github/workflows tests.yml / deploy.yml"]:::mod
        O_DOCS["Docs: ADR 0001 (PWA-Routing /kunde)<br/>specs/customer/customer-pwa.md · HAP-Designdokumente<br/>strategy/pp-team-integration.md · CODEOWNERS"]:::neu
    end

    %% ================================ Beziehungen =========================
    PWA_SCR --> PWA_CMP
    PWA_SCR --> PWA_HOOK
    PWA_SCR --> PWA_SVC
    PWA_HOOK --> PWA_SVC
    PWA_SVC --> PWA_UTIL

    SV_PUB -->|REST| P_API
    SV_PRIZE -->|REST| P_API2
    SV_PRIZE -->|REST| A_API
    SV_ACC -->|REST| A_API
    SV_PUSH -->|REST| A_API

    P_API --> P_DOM1
    P_API --> P_DOM4
    P_API2 --> P_DOM2
    P_API2 --> P_DOM3
    A_API --> A_DOM
    P_DOM2 --> D_MOD
    P_DOM3 --> M_CUST_MOD
    A_DOM --> M_CUST_MOD
    D_NEW --> CO_NEW
    D_NEW --> A_DOM
    P_DOM4 --> CO_NEW
    E_NEW --> E_MOD

    F_DASH --> F_SHARED_NEW
    F_CLOCK --> F_SHARED_NEW
    F_SHARED_NEW -->|REST| M_ORG_NEW
    F_SHARED_NEW -->|REST| P_API2
    F_DRAW_NEW -->|REST| D_MOD
    F_TICKET -->|REST| M_CUST_NEW
    F_TICKET -->|REST| E_NEW
    F_SA_MOD -->|REST| M_ORG_MOD
    F_SA_NEW -->|REST| M_ORG_NEW

    class PWA,BE,FE,OPS,BE_PORTAL,BE_ACC,BE_DRAW,BE_EXP,BE_MEM,BE_CORE,PWA_SCR,PWA_CMP,PWA_HOOK,PWA_SVC,PWA_UTIL,LEG grp
```
