import pandas as pd

"""
This file combines the results of all workers into one CSV file.
Just change the contents of csv_files, then run.
"""
# List of your CSV file paths
csv_files = ["path_to_file_1", "path_to_file_2", "path_to_file_3"]
# Read first file with header
df = pd.read_csv(csv_files[0])

# Append the rest without headers
for file in csv_files[1:]:
    df_temp = pd.read_csv(file, header=0)
    df = pd.concat([df, df_temp], ignore_index=True)

# Save to a new CSV
df.to_csv('appended_files.csv', index=False)