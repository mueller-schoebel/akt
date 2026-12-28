# Customer Management Year Integration Checklist

## ✅ Checklist for Developers

When implementing similar year filtering:

- [ ] Extend service method with `year` parameter
- [ ] Add route with `year` query parameter
- [ ] Default to `YearContext.get_current_year()` if not specified
- [ ] Add year filtering to model `to_dict()` method
- [ ] Pass year parameter to frontend service
- [ ] Use `useYear()` hook in component
- [ ] `useEffect` with `currentYear` as dependency
- [ ] Write tests for year filtering
- [ ] Make test fixtures year-aware
- [ ] Update documentation
