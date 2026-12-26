## WYGIWYH config

This is config for setting up [wygiwyh](https://github.com/eitchtee/WYGIWYH) for a very specific use case.

> Note: These configs are for [wygiwyh's import yaml schema](https://github.com/eitchtee/WYGIWYH/wiki/Import#version-1).

#### Files

- accounts.csv - CSV file containing accounts (finanacial accounts, not user accounts) that will be used with wygiwyh
- accounts.yaml - YAML config for mapping the import of the accounts from accounts.csv to wygiwyh
- idfc.yaml - YAML config for mapping the import of IDFC accounts (incl Savings and CC)
- kkbk.yaml - YAML config for mapping the import of KKBK accounts (only Savings)
  > There are expected to be some headers in this file, either remove them to make sure first line is the column headers, or update the config's skip_lines to skip the header row
- kkbk_cc.yaml - YAML config for mapping the import of KKBK CC accounts (only CC)

> Note: For these [files](####Files) to work as expected, make sure to download the default CSVs for IDFC and Debit/Credit for KKBK. The CC transactions for IDFC follow the same format as the default IDFC CSV. But the KKBK CC transactions come as PDFs, so refer to [CC Script's README](cc_script/README.md) to help convert them to CSVs.

> Please take a look at samples of the CSV files to understand the expected format.

**The config are expected to only work with CSVs matching the Sample CSV formats.**
