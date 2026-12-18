"""Additional role assessments. First option is correct before shuffling."""

bank = {
    "backend": (
        [
            (
                "Which HTTP status means a resource was created?",
                "201",
                "204",
                "404",
                "503",
            ),
            (
                "What enforces unique email values under concurrent writes?",
                "Database unique constraint",
                "Client check",
                "Retry loop",
                "Log entry",
            ),
        ],
        "Design a safe retry strategy for a payment endpoint",
        "idempotency key retry transaction duplicate",
    ),
    "dataeng": (
        [
            (
                "What does a watermark help track in a stream?",
                "Event-time progress",
                "Password strength",
                "Disk format",
                "Source code coverage",
            ),
            (
                "Which pattern loads only new or changed records?",
                "Incremental load",
                "Full refresh",
                "Table drop",
                "Cross join",
            ),
        ],
        "Design a pipeline that can replay late events safely",
        "partition dedup watermark retry checkpoint",
    ),
    "devops": (
        [
            (
                "What does a Kubernetes readiness probe determine?",
                "Whether to receive traffic",
                "Image size",
                "Build duration",
                "Node count",
            ),
            (
                "Which Terraform command previews proposed changes?",
                "terraform plan",
                "terraform destroy",
                "terraform fmt",
                "terraform output",
            ),
        ],
        "Plan a low-risk service rollout and recovery",
        "canary rollback metrics alert traffic",
    ),
    "frontend": (
        [
            (
                "What makes a native button keyboard accessible by default?",
                "Built-in focus and activation",
                "A CSS class",
                "A div wrapper",
                "A title attribute",
            ),
            (
                "What should identify a React list item across reorders?",
                "Stable item ID",
                "Array index",
                "Random number per render",
                "List length",
            ),
        ],
        "Improve a slow product page and verify the impact",
        "measure image cache bundle render",
    ),
    "mobile": (
        [
            (
                "Where should a mobile app store a refresh token?",
                "OS secure credential storage",
                "Plain text file",
                "Public logs",
                "Analytics events",
            ),
            (
                "What keeps network requests from blocking interactions?",
                "Asynchronous I/O",
                "Blocking the UI thread",
                "Busy waiting",
                "Disabling input",
            ),
        ],
        "Design offline editing with reliable synchronization",
        "local queue retry conflict sync",
    ),
    "qa": (
        [
            (
                "What reduces timing-related browser test failures?",
                "Wait for an observable condition",
                "Always sleep one second",
                "Ignore errors",
                "Skip assertions",
            ),
            (
                "Which test checks for a previously fixed defect?",
                "Regression test",
                "Load generator",
                "Code formatter",
                "Deployment script",
            ),
        ],
        "Investigate an intermittent checkout test failure",
        "logs reproduce isolate data wait",
    ),
}

tasks = {
    "backend": (
        "Given HTTP status integers x, count server errors from 500 to 599 inclusive.",
        [([200, 500, 503], 2), ([], 0), ([499, 599, 600], 1)],
    ),
    "dataeng": (
        "Given [key, value] pairs with string keys and integer values, sum values per key and "
        "return a dictionary.",
        [
            ([["a", 1], ["a", 2]], {"a": 3}),
            ([], {}),
            ([["x", -2], ["y", 0]], {"x": -2, "y": 0}),
        ],
    ),
    "devops": (
        "Return the longest consecutive run of failed checks (zeros) in a list of 0 and 1.",
        [([0, 0, 1, 0], 2), ([], 0), ([1, 0, 0, 0], 3)],
    ),
    "frontend": (
        "Return the first occurrence of each string in x in original order.",
        [(["a", "b", "a"], ["a", "b"]), ([], []), (["b", "a"], ["b", "a"])],
    ),
    "mobile": (
        "Given a list x of integer battery percentages, return the first index below 20, or -1 if "
        "none.",
        [([80, 20, 19], 2), ([], -1), ([0, 88], 0)],
    ),
    "qa": (
        'Given strings in x, return zero-based indices where the result equals "fail".',
        [(["pass", "fail"], [1]), ([], []), (["fail", "fail", "skip"], [0, 1])],
    ),
}
