"""Verifies sections 10 to 13 of the design: environments, releases and figures."""

from conftest import git, write


def released_up_to_regression(project):
    project.tested(project.the_task)
    entry = project.entry("regression")
    project.do("qa", "claim", entry)
    project.do("qa", "pass", entry)


def test_a_release_needs_the_users_approval(reviewed):
    released_up_to_regression(reviewed)
    before = git(reviewed.root, "rev-parse", "main")
    assert "approv" in reviewed.refuse("main", "publish", "v1")
    assert git(reviewed.root, "rev-parse", "main") == before


def test_a_release_needs_a_passed_regression_of_what_is_released(reviewed):
    reviewed.tested(reviewed.the_task)
    assert "regression" in reviewed.refuse("main", "publish", "v1", "--approved")


def test_a_release_moves_main_and_sets_a_tag(reviewed):
    released_up_to_regression(reviewed)
    reviewed.do("main", "publish", "v1", "--approved")
    develop = git(reviewed.root, "rev-parse", "develop")
    assert git(reviewed.root, "rev-parse", "main") == develop
    assert git(reviewed.root, "rev-parse", "v1^{commit}") == develop
    assert (reviewed.root / f"src/{reviewed.the_task}.sh").exists()


def test_new_code_after_the_regression_needs_a_new_one(reviewed):
    released_up_to_regression(reviewed)
    git(reviewed.root, "checkout", "-q", "develop")
    write(reviewed.root, {"qa/scenarios/more.md": "scenarios alone change nothing\n"})
    write(reviewed.root, {"src/late.sh": "true\n"})
    assert "regression" in reviewed.refuse("main", "publish", "v1", "--approved")
    assert reviewed.entry("regression") in reviewed.do("qa", "next")


def test_an_environment_has_one_user_at_a_time(project):
    project.do("qa", "env", "take", "qa-1", "--for", "t-1")
    assert "t-1" in project.refuse("developer", "env", "take", "qa-1", "--for", "t-2")
    assert "t-1" in project.do("main", "env", "list")
    project.do("qa", "env", "free", "qa-1")
    project.do("developer", "env", "take", "qa-1", "--for", "t-2")


def test_only_known_environments_can_be_taken(project):
    assert "qa-1" in project.refuse("qa", "env", "take", "qa-9", "--for", "t-1")


def test_the_board_groups_tasks_by_status(started):
    said = started.do("main", "board")
    assert "Ready for Dev (1)" in said
    assert started.the_task in said


def test_the_figures_show_where_work_came_back(started):
    started.developed(started.the_task)
    started.do("reviewer", "claim", started.the_task)
    started.do("reviewer", "return", started.the_task, "--to", "dev", "--blocking", "AC-1 fails")
    said = started.do("main", "stats")
    assert "In Review: returned 1" in said
    assert "In Progress: submitted 1" in said


def test_a_release_names_the_factory(reviewed):
    released_up_to_regression(reviewed)
    git(reviewed.root, "checkout", "-q", "develop")
    write(reviewed.root, {"README.md": "# Log\n"})
    assert "Built with" in reviewed.refuse("main", "publish", "v1", "--approved")


def test_about_shows_the_legal_notice(project):
    said = project.do("main", "about")
    assert "free of charge" in said
    assert "Affero General Public License" in said


def test_the_figures_show_what_each_role_spent(started):
    task = started.the_task
    started.do("main", "spent", task, "developer", "sonnet", "1000")
    started.do("main", "spent", task, "developer", "sonnet", "500")
    started.do("main", "spent", task, "reviewer", "opus", "700")
    said = started.do("main", "stats")
    assert "developer sonnet: 1500 tokens in 2 runs" in said
    assert "reviewer opus: 700 tokens in 1 runs" in said
