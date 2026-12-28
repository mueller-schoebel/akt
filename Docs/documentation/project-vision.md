# AdventskalenderTombola - Project Vision

## 🎯 Project Vision

**AdventskalenderTombola** is management software for the **administration and evaluation of Advent calendar tombola events**. The software supports organizers in the complete execution of Advent calendar lotteries: from prize management through the draw process to tax-compliant documentation.

## 🎄 Core Concept

### The Business Logic

An **Advent calendar tombola** is a lottery where:

- **Prizes** are raffled (multiple prizes possible per day from Dec 1-24)
- **Advent calendars with winning numbers** are sold to buyers
- **Donors** provide the prizes
- The **draw** distributes prizes evenly across 24 days
- Each prize is assigned to a **day** and **winning number**
- Winning numbers can optionally be assigned to buyers (not all buyers need to be known and linked)

### The Challenge

The software solves the following complex tasks:

1. **Fair Prize Management**
   - Recording all donated prizes
   - Documenting donors (for thank you notes, tax authorities)

2. **Intelligent Draw** with Constraints:
   - ✅ **Even Distribution**: Distribute prizes across 24 days
   - ✅ **Multiple Winner Limits**: Same winning number not too often
   - ✅ **Date Range Constraints**: Certain prizes only in defined periods
   - ✅ **Block Draws**: Multiple related prizes on the same day

3. **Buyer Management**
   - Optional recording of buyers with contact details
   - Assignment of winning numbers to buyers

4. **Tax Authority Documentation**
   - Traceable documentation of all prizes and donors
   - Export for tax purposes
   - Transparent win history

## 👥 Target Audience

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

## 🌟 Unique Selling Points

1. **Constraint-Based Draw**: Intelligent distribution algorithms with flexible rules
2. **Tax Authority Ready**: Complete documentation for tax purposes
3. **Donor Management**: Tracking and thanking donors
4. **Block Draws**: Intelligently distribute related prizes
5. **Modern & Secure**: Enterprise-level security and modern architecture

## 📚 Detailed Documentation

For comprehensive information about the project:

- **[Business Requirements](../documentation/specs/requirements/business-requirements.md)** - Detailed business logic and requirements
- **[Technology Philosophy](../documentation/architecture/technology-philosophy.md)** - Technology choices and development principles
- **[Architecture Overview](../documentation/architecture/architecture-overview.md)** - Technical architecture
- \*\*\*\* - Security measures and implementation

## 📞 Contact & Support

- **Repository**: MaxNize/AdventskalenderTombola
- **Documentation**: `/Docs` directory
- **Issues**: GitHub Issues for bugs and features
