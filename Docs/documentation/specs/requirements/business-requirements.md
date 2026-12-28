# Business Requirements

This document outlines the core business logic and requirements for the AdventskalenderTombola system.

## 🎄 Core Concept

**AdventskalenderTombola** is management software for Advent calendar tombola events, supporting organizers in the complete execution of Advent calendar lotteries: from prize management through the draw process to tax-compliant documentation.

## 🎯 Business Logic

### The Lottery Process

An **Advent calendar tombola** is a lottery where:

- **Prizes** are raffled (multiple prizes possible per day from Dec 1-24)
- **Advent calendars with winning numbers** are sold to buyers
- **Donors** provide the prizes
- The **draw** distributes prizes evenly across 24 days
- Each prize is assigned to a **day** and **winning number**
- Winning numbers can optionally be assigned to buyers (not all buyers need to be known and linked)

### Key Challenges Solved

1. **Fair Prize Management**
   - Recording all donated prizes
   - Documenting donors (for thank you notes, tax authorities)

2. **Intelligent Draw** with Constraints:
   - ✅ **Even Distribution**: Distribute prizes across 24 days
   - ✅ **Multiple Winner Limits**: Same winning number not too often
   - ✅ **Date Range Constraints**: Certain prizes only in defined periods (e.g., "only between Dec 3-10")
   - ✅ **Block Draws**: Multiple related prizes on the same day

3. **Buyer Management**
   - Optional recording of buyers with contact details
   - Assignment of winning numbers to buyers

4. **Tax Authority Documentation**
   - Traceable documentation of all prizes and donors
   - Export for tax purposes
   - Transparent win history

## 👥 User Roles

### Organizers/Administrators (Primary Users)

- **Prize Management**: Record prizes, assign donors
- **Buyer Management**: Record buyers, assign winning numbers
- **Perform Draws**: With intelligent constraints
- **Documentation**: Reports for tax authorities, donors, public relations
- **Winner Management**: Prize handover tracking

### System Administrators

- User management (multi-user system)
- System configuration
- Backup and data security

## 🎮 Core Features

### Phase 1 (MVP - Current)

**Authentication & User Management**

- ✅ User registration and login
- ✅ JWT authentication
- ✅ Role system (User/Admin)
- ✅ API with Swagger UI (development)

### Phase 2 (Core Features - In Development)

**Master Data Management**

- ⏳ **Prize Management**: CRUD for prizes with donors, value, category
- ⏳ **Buyer Management**: CRUD for buyers with winning numbers
- ⏳ **Donor Management**: CRUD for donors (for thank you notes)

**Intelligent Draw**

- ⏳ **Draw Engine** with constraint solver:
  - Even distribution across 24 days
  - Multiple winner limits
  - Date range constraints (prize only in certain period)
  - Block draws (multiple prizes together)
- ⏳ **Preview & Simulation**: Test draws before finalization
- ⏳ **Manual Adjustments**: Fine-tuning possible after draw

**Documentation & Export**

- ⏳ **Winner List**: Overview of all winners per day
- ⏳ **Tax Authority Export**: Structured documentation for taxes
- ⏳ **Donor Thank You List**: List of all donors for public relations
- ⏳ **PDF Generation**: Professional reports

### Phase 3 (Advanced Features - Future)

**Automation**

- 🔮 **Handover Tracking**: Track prize handover status
- 🔮 **Reminders**: Automatic reminders for unclaimed prizes

**Analytics & Reporting**

- 🔮 **Dashboard**: Statistics on sales, wins, donations
- 🔮 **Sales Tracking**: Which winning numbers are sold?
- 🔮 **Donor Analytics**: Who donated what value?

**Extended Features**

- 🔮 **Multi-language**: i18n support
- 🔮 **Mobile App**: Native app for iOS/Android
- 🔮 **Multi-tenancy**: Manage multiple tombolas simultaneously
- 🔮 **API for External Tools**: Integration with other systems

## 🌟 Unique Selling Points

1. **Constraint-Based Draw**: Intelligent distribution algorithms with flexible rules
2. **Tax Authority Ready**: Complete documentation for tax purposes
3. **Donor Management**: Tracking and thanking donors
4. **Block Draws**: Intelligently distribute related prizes
5. **Modern & Secure**: Enterprise-level security and modern architecture

## 📊 Detailed Business Logic

See [Draw Algorithm & Workflow](draw-algorithm.md) for:

- Data model and entity relationships
- Draw constraint satisfaction algorithm
- Multi-phase execution workflow
- Detailed scenario examples
