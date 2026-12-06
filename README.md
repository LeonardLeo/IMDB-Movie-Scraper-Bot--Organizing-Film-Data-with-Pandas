# Movie Metadata Extraction and Analysis

The original project was an exercise in collecting movie information and turning it into a table for analysis. The historical scraper is retained in the repository for reference, but the current redevelopment uses locally obtained, authorised data files instead of making requests to IMDb web pages.

IMDb's [non-commercial dataset terms](https://help.imdb.com/article/imdb/general-information/can-i-use-imdb-data-in-my-software/G5JTRESSHJBBHTGX) prohibit scraping its website and restrict redistribution of its data. For personal, non-commercial analysis, obtain the files from the [official dataset page](https://www.imdb.com/interfaces/), review the terms and keep downloaded data and generated movie tables private. The public repository will contain the processing code and invented test examples, not an IMDb database.

The original scraped CSV is not present in this repository. Any new official dataset snapshot is a separate source and cannot be described as the original project data.

The redevelopment is in progress. The new workflow will validate title identifiers, retain missing ratings as missing, combine title and rating files, and provide a reproducible local analysis. Certificate and gross earnings are not available in the two selected official files, so those fields will not be fabricated.
