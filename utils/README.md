## Optional data utilities

The 'save_dataset_images.py' script provides a simple utility that will programmatically download the images from the URLs and save them to a local directory. However, some links may still require manual download or a retry.

To use the pipeline, provide values for the 'path_to_data' and 'updated_data_path' variables in the 'save_dataset_images.py' script. The 'path_to_data' variable should point to the csv file containing the data samples, and the 'updated_data_path' variable should point to the location where the updated csv file will be saved after the download process is complete.

After the download has completed, please check the location of the final updated csv file to double check any samples that may not have downloaded properly. 
