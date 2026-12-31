/**
 * @name Rootcheck fixture paths
 * @description Emit one location per synthetic module.
 * @kind problem
 * @problem.severity recommendation
 * @id python/rootcheck-fixture
 */
import python

from Module m
where m.getName() = "alpha" or m.getName() = "beta"
select m, "Fixture module."
