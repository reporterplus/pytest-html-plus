Command Line Options
====================

The CLI supports various parameters to customize report generation, formatting, delivery, and behavior across CI or local workflows.

Overview
--------
.. list-table:: CLI Options
   :header-rows: 1
   :widths: 20 40 15 40

   * - **Option**
     - **Description**
     - **Default**
     - **Use Case**
   * - ``--plus-profile``
     - Load a named profile from ``pyproject.toml``
     - ``None``
     - Reuse a standard reporting configuration across local runs and CI
   * - ``--plus-output``
     - Control which captured stdout/stderr streams are included in reports
     - ``all``
     - Reduce report size by omitting output from passing tests or all tests
   * - ``--json-report``
     - Name of the JSON report file generated alongside the HTML report
     - ``final_report.json``
     - Use in CI to parse/export test metadata
   * - ``--capture-screenshots``
     - When to capture screenshots
     - ``failed``
     - Useful in flaky UI tests to get screenshots on failure
   * - ``--plus-no-html``
     - Disable HTML report generation
     - ``False``
     - Useful when integrating. ``--plus-email`` will be disabled if this flag is set
   * - ``--plus-output``
     - Control which captured stdout/stderr streams are included in reports
     - ``all``
     - Reduce report size by omitting output from passing tests or all tests
   * - ``--plus-similar-errors=true|false``
     - Identify matching final error messages and add navigation badges; CLI overrides TOML
     - ``true``
     - Navigate related failures; disable with ``--plus-similar-errors=false``. See :doc:`../Features/similar-errors`
   * - ``--html-output``
     - Directory for HTML output
     - ``report_output``
     - Customize output directory per CI job
   * - ``--worker-json-dir``
     - Directory for partial JSON reports of pytest-xdist workers
     - ``.pytest_worker_jsons``
     - Write to a writable volume in read-only containers
   * - ``--should-open-report``
     - Auto-open report after run
     - ``failed``
     - Open only when failures occur locally
   * - ``--plus-email``
     - Send HTML report via email
     - ``False``
     - Enable in scheduled test runs (nightly builds)
   * - ``--generate-xml``
     - Generate a combined XML for CI/coverage
     - ``False``
     - Integrate with CI tools expecting JUnit XML
   * - ``--xml-report``
     - Path for XML report
     - ``None``
     - Useful when generating multiple output types
   * - ``--env`` or ``--environment`` or ``--rp-env``
     - Include environment variables in the execution metadata.
     - Default: None
     - Useful for adding CI or custom environment metadata (safe values only).
   * - ``--git-branch``
     - Branch name to display in the report.
     - Default: "NA"
     - Useful when running tests manually or when CI does not provide branch information.
   * - ``--git-commit``
     - Commit SHA to display in the report.
     - Default: "NA"
     - Useful for ensuring traceability when CI does not set commit environment variables.




Detailed Option Usage
---------------------

For detailed information, examples, and best practices for each parameter, see:

.. toctree::
   :maxdepth: 1
   :caption: CLI Flags Explained

   cli/json-report
   cli/capture-screenshots
   cli/plus-output
   cli/html-output
   cli/worker-json-dir
   cli/send-email
   cli/should-open-report
   cli/generate-xml
   cli/xml-report

Similar errors (optional)
-------------------------

Matching error badges are enabled by default. Use
``--plus-similar-errors=false`` to disable them. See :doc:`../Features/similar-errors` for configuration, navigation,
JSON metadata, and a runnable demo.
