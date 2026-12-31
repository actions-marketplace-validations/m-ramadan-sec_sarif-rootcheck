/**
 * @name Rootcheck fixture paths
 * @description Emit one location per synthetic module.
 * @kind problem
 * @problem.severity recommendation
 * @id python/rootcheck-fixture
 */
import python

from Call c
where c.getLocation().getFile().getBaseName() in ["alpha.py", "beta.py"]
select c, "Fixture call."
