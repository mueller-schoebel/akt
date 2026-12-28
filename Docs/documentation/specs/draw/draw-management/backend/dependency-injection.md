# Dependency Injection Pattern

The draw algorithm is injected via constructor injection in `DrawService`:

```python
from app.services.draw_service import DrawService, set_draw_service
from app.services.draw_algorithm import RealDrawAlgorithm

# Replace mock with real algorithm
real_algorithm = RealDrawAlgorithm()
real_service = DrawService(real_algorithm)
set_draw_service(real_service)
```

This pattern allows the draw algorithm to be swapped out without changing the service implementation, enabling easy testing and production deployment.
