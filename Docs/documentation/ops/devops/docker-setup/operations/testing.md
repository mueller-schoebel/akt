# Testing in Docker

The images contain only the running application: no tests, no pytest and no Node.js. Run the tests
from the checkout instead, for example `make test`, or `make agent-run TARGET=test-backend`.

For checks of the images themselves, see [Docker Image CI Checks and Scanning](image-scanning.md) and
[Published Images](published-images.md).
