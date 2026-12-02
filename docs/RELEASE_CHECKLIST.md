# Release Checklist

- [ ] All CI checks green (backend, frontend, e2e)
- [ ] Alembic migrations reviewed and applied on staging
- [ ] Security review: secrets, CORS, rate limits, headers, dependency audit
- [ ] Qualified clinical review of safety rules and onboarding copy
- [ ] Legal review of DPDP obligations, privacy policy and terms
- [ ] Provider integrations: written approval for each live provider; mocks labelled
- [ ] Data source attribution visible (USDA, Open Food Facts)
- [ ] Backup + restore drill completed
- [ ] Accessibility audit (WCAG 2.1 AA) on core flows
- [ ] Monitoring and error reporting configured
