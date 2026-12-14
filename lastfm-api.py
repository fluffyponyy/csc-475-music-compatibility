# my files
from generate_user_data import create_both_dataframes, convert_2_date
from cleaning import clean_tags
from process_data import print_compatibility_and_top_tags, get_top_tags, get_top_percentile, create_playlist, print_playlist

import matplotlib.pyplot as plt
import datetime
import sys
import numpy as np
from pathlib import Path

# CSV files from https://benjaminbenben.com/lastfm-to-csv/

USERNAME_A = "fluffyponyy"
USERNAME_B = "devanasson"

DATE_START_STR = "1 Jan 2026, 00:00" # time duration to compare both users to
DATE_END_STR = "1 Oct 2026, 23:59"

OVER_TIME = False                    # true: graph of the score at each FREQUENCY checkpoint (CUMULATIVE applies); false: one score for the whole DATE_START..DATE_END period, plus shared tags and a 20 song playlist
CUMULATIVE = False                   # only relevant if OVER_TIME = true; if true: each checkpoint's score will include the data from the previous checkpoint as well
FREQUENCY = "monthly"                 # options: monthly, weekly, daily

TRACK_FILTER = "playcount3"         # options: playcount0, playcount1, playcount2, playcount3, top_25pct, top_50pct

FILTERS = {
    "playcount0": lambda df: df[df['playcount'] > 0],
    "playcount1": lambda df: df[df['playcount'] > 1],
    "playcount2": lambda df: df[df['playcount'] > 2],
    "playcount3": lambda df: df[df['playcount'] > 3],
    "top_25pct": lambda df: get_top_percentile(df, 0.25),
    "top_50pct": lambda df: get_top_percentile(df, 0.50),
}

TAG_TYPES = ["album", "track", "artist"]
TYPE_WEIGHTS = {"artist": 1.0, "album": 0.5, "track": 0.15}

# each entry = one compatibility score
METHODS = {
    "unweighted":                {"weights": None,         "popularity": False},
    "weighted":                  {"weights": TYPE_WEIGHTS, "popularity": False},
    "weighted, popularity":      {"weights": TYPE_WEIGHTS, "popularity": True},
}

# create custom output folder name
output_folder_name = (
    f"{USERNAME_A}-{USERNAME_B}-"
    f"{convert_2_date(DATE_START_STR).strftime('%Y-%m-%d')}-"
    f"{convert_2_date(DATE_END_STR).strftime('%Y-%m-%d')}-"
    f"{TRACK_FILTER}-"
    f"{'cumulative-' if CUMULATIVE else ''}"
    f"{f'over_time_{FREQUENCY}' if OVER_TIME else 'one_score'}"
)
output_dir = Path("outputs") / output_folder_name
output_dir.mkdir(parents=True, exist_ok=True)

# save stdout into the folder
log_path = output_dir / "text-output.txt"
sys.stdout = open(log_path, "wt", encoding="utf-8")

'''
Apply globally selected filter to playcount column of a user's dataframe
'''
def filter_tracks(df):
    df = df.sort_values("playcount", ascending=False)
    return FILTERS[TRACK_FILTER](df)

'''
Return dictionary, only of cleaned user track/album/artist tags
'''
def get_user_tags(df):
    return {t: clean_tags(df, f"{t}_tags") for t in TAG_TYPES}

'''
Creates a dictionary of (tag:score) key-value pairs
Takes optional weight argument to weight each type of tag differently
Errors if passed tag dictionary does not have any tags for any type
'''
def build_tag_dict(df, tags, weights=None, popularity=False):
    list_listeners = df['artist_listeners'].tolist()[::1]   # only usage of df is to extract listeners column

    if weights is None: # proceed to unweighted calculations
        length = 0
        for t in TAG_TYPES:
            length+=len(tags[t]) 
        if length == 0:
            print("ERROR NO TAGS") # will print if no artist/track/album tags found
            return
        all_tags = tags[TAG_TYPES[0]] # define variable
        for t in TAG_TYPES[1:]: all_tags = all_tags + tags[t] # concatenate all the tags for each type of item
        return get_top_tags(all_tags, listeners=list_listeners if popularity else None) # make a dictionary of unique tags, sorted from highest to lowest overall weighted score

    # proceed to weighted calculations
    combined = {}
    for t, w in weights.items(): # dictionary of tagtype:weightvalue
        for tag, v in get_top_tags(tags[t], listeners=list_listeners if popularity else None, weight=w).items(): # get weighted score dictionary
            combined[tag] = combined.get(tag, 0) + v # sum same tag's weighted score across tag types
    return dict(sorted(combined.items(), key=lambda kv: kv[1], reverse=True))


user_a_df, user_b_df = create_both_dataframes(USERNAME_A, USERNAME_B, convert_2_date(DATE_START_STR), convert_2_date(DATE_END_STR))

all_results = []
end_dates = []
start_date = convert_2_date(DATE_START_STR)
top_contributing_tags = []
a_top_dict = {}
b_top_dict = {}
date_constant = datetime.timedelta(7) # default to weekly
if FREQUENCY == "daily":
    date_constant = datetime.timedelta(1)
elif FREQUENCY == "monthly":
    date_constant = datetime.timedelta(30)

if not OVER_TIME:
    date_constant = convert_2_date(DATE_END_STR) - start_date   # one window = the whole period
    
prev_date = start_date
if convert_2_date(DATE_END_STR) - prev_date < date_constant:
    raise ValueError(f"{FREQUENCY} frequency needs a date range of at least {date_constant} day(s)")
current_date = prev_date + date_constant

# loop only executes once if set to !OVER_TIME
while prev_date < convert_2_date(DATE_END_STR):
    if CUMULATIVE:
        start_date = start_date
    else:
        start_date = prev_date

    user_a_df, user_b_df = create_both_dataframes(USERNAME_A, USERNAME_B, start_date, current_date)

    end_dates.append(current_date)
    prev_date = current_date
    current_date = current_date + date_constant
    if (current_date - convert_2_date(DATE_END_STR)) > datetime.timedelta(0) and (current_date - convert_2_date(DATE_END_STR)) < date_constant:
        current_date = convert_2_date(DATE_END_STR)

    a_top = filter_tracks(user_a_df)
    b_top = filter_tracks(user_b_df)
    a_top_dict = a_top
    b_top_dict = b_top

    if a_top.empty or b_top.empty:
        print(f"\nskipping window ending {end_dates[-1]}: no tracks left after filtering\n")
        end_dates.pop()
        continue

    a_tags = get_user_tags(a_top)
    b_tags = get_user_tags(b_top)

    results = {}
    for name, m in METHODS.items():
        print(f"=== method: {name} ===")
        a_dict = build_tag_dict(a_top, a_tags, m["weights"], m["popularity"])
        b_dict = build_tag_dict(b_top, b_tags, m["weights"], m["popularity"])

        if not a_dict or not b_dict:
            results = None
            break

        print(f"= {prev_date} to {current_date} =")
        results[name], contributing_tags = print_compatibility_and_top_tags(a_dict, b_dict)
        print("\n")
    
    if results is None:
        print(f"skipping window ending {end_dates[-1]}: no tags")
        end_dates.pop()
        continue
    all_results.append(results)

if not OVER_TIME:
    if not all_results: sys.exit("nothing left in that period after filtering")
    a_dict = build_tag_dict(a_top_dict, a_tags, TYPE_WEIGHTS) # default to weighted w/o popularity for single-score setting
    b_dict = build_tag_dict(b_top_dict, b_tags, TYPE_WEIGHTS)
    score, shared = print_compatibility_and_top_tags(a_dict, b_dict)
    playlist = create_playlist(a_top_dict.copy(), b_top_dict.copy(), shared, TYPE_WEIGHTS)
    print_playlist(playlist, f"{USERNAME_A} x {USERNAME_B} (score {score:.3f})")
    sys.exit() # do not plot

# Create a line plot
# x = date checkpoints
# y = caculated compatibility score
# seperate lines: different types of playcount filters
plt.figure(figsize=(16, 6))
cmap = plt.get_cmap("viridis")
colors = cmap(np.linspace(0, 1, len(METHODS)))

for color, name in zip(colors, METHODS):
    plt.plot(
        end_dates,
        [r[name] for r in all_results],
        label=name,
        color=color,
        linestyle="--",
        marker="o",
    )

plt.title('Compatibility Over Time - ' + USERNAME_A + " and " + USERNAME_B, loc = "left")
plt.title(TRACK_FILTER, loc = "right")
plt.xlabel('end date')
plt.ylabel('compatibility score')
plt.legend()
plt.grid(True)
plt.xticks(end_dates)
plt.gcf().autofmt_xdate()   # tilts the date labels
plt.savefig(f"{output_dir}/graph.jpg", dpi = 400)
plt.show()
