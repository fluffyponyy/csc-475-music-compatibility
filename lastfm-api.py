# my files
from generate_user_data import create_both_dataframes, convert_2_date
from cleaning import clean_tags
from process_data import print_compatibility_and_top_tags, get_top_tags, get_top_percentile

import matplotlib.pyplot as plt
import datetime
import pandas as pd
import sys

USERNAME_A = "fluffyponyy"
USERNAME_B = "devanasson"

# CSV files from https://benjaminbenben.com/lastfm-to-csv/

# time duration to compare both users to
# date_end_str = "27 Oct 2026, 23:59"

DATE_START_STR = "1 Jan 2025, 00:00"
DATE_END_STR = "27 Oct 2026, 23:59"

CUMULATIVE = False # if set to true: each checkpoint's score will include the data from the previous checkpoint as well
FREQUENCY = "weekly" # options: monthly, weekly, daily

user_a_df, user_b_df = create_both_dataframes(USERNAME_A, USERNAME_B, convert_2_date(DATE_START_STR), convert_2_date(DATE_END_STR))


# ---------- config ----------
# the 2 "top tracks" techniques from your comments, add more by adding a lambda
FILTERS = {
    "playcount>2": lambda df: df[df['playcount'] > 2],
    "playcount>0": lambda df: df[df['playcount'] > 0],
    "playcount>1": lambda df: df[df['playcount'] > 1],
    "top_25pct": lambda df: get_top_percentile(df, 0.25),
}
TRACK_FILTER = "playcount>1"

TAG_TYPES = ["album", "track", "artist"]
TYPE_WEIGHTS = {"artist": 1.0, "album": 0.5, "track": 0.15}

# each entry = one compatibility score
# weights=None -> all tag types lumped together equally, otherwise weighted per type
METHODS = {
    "unweighted":                {"weights": None,         "popularity": False},
    "weighted":                  {"weights": TYPE_WEIGHTS, "popularity": False},
    "weighted, with popularity": {"weights": TYPE_WEIGHTS, "popularity": True},
}
SHOW_DICTS = False   # print each user's tag dict per method


# ---------- helpers ----------
def filter_tracks(df):
    df = df.sort_values("playcount", ascending=False)
    return FILTERS[TRACK_FILTER](df)

def get_user_tags(df):
    return {t: clean_tags(df, f"{t}_tags") for t in TAG_TYPES}

def build_tag_dict(df, tags, weights=None, popularity=None):
    # popularity = (lowest, highest) or None
    listeners = df['artist_listeners'].tolist()   # per row, same order as the tag lists

    def top(tag_list, listener_list, weight):
        if popularity is None: return get_top_tags(tag_list, weight=weight)
        return get_top_tags(tag_list, *popularity, weight, listener_list)

    if weights is None:
        length = 0
        for t in TAG_TYPES:
            length+=len(tags[t]) 
        if length == 0:
            print("ERROR NO TAGS")
            return
        all_tags = tags[TAG_TYPES[0]]
        for t in TAG_TYPES[1:]: all_tags = all_tags + tags[t]
        return top(all_tags, listeners * len(TAG_TYPES), 1.0)

    combined = {}
    for t, w in weights.items():
        for tag, v in top(tags[t], listeners, w).items():
            combined[tag] = combined.get(tag, 0) + v
    return dict(sorted(combined.items(), key=lambda kv: kv[1], reverse=True))


# ---------- run ----------
all_results = []
end_dates = []
start_date = convert_2_date(DATE_START_STR)
date_constant = datetime.timedelta(7) # default to weekly
if FREQUENCY == "daily":
    date_constant = datetime.timedelta(1)
elif FREQUENCY == "monthly":
    date_constant = datetime.timedelta(30) #TODO: proper per-month like june etc

prev_date = start_date
if convert_2_date(DATE_END_STR) - prev_date < date_constant:
    raise ValueError(f"{FREQUENCY} frequency needs a date range of at least {date_constant} day(s)")
current_date = prev_date + date_constant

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

    if a_top.empty or b_top.empty:
        print(f"skipping window ending {end_dates[-1]}: no tracks left after filtering", file=sys.stderr)
        end_dates.pop()
        continue

    a_tags = get_user_tags(a_top)
    b_tags = get_user_tags(b_top)

    # lowest / highest listeners between BOTH users' artists
    lowest  = min(a_top['artist_listeners'].min(), b_top['artist_listeners'].min())
    highest = max(a_top['artist_listeners'].max(), b_top['artist_listeners'].max())

    results = {}
    for name, m in METHODS.items():
        pop = (lowest, highest) if m["popularity"] else None
        a_dict = build_tag_dict(a_top, a_tags, m["weights"], pop)
        b_dict = build_tag_dict(b_top, b_tags, m["weights"], pop)

        if not a_dict or not b_dict:
            results = None
            break

        if SHOW_DICTS:
            print(f"user A: {a_dict}")
            print(f"user B: {b_dict}")

        print(name)
        results[name] = print_compatibility_and_top_tags(a_dict, b_dict)
    
    if results is None:
        print(f"skipping window ending {end_dates[-1]}: no tags", file=sys.stderr)
        end_dates.pop()
        continue
    all_results.append(results)

# Create a line plot
# x = date checkpoints
# y = caculated 
# seperate lines: different types of compatibility measuring methods
for name in METHODS:
    plt.plot(end_dates, [r[name] for r in all_results], label=name, linestyle='--', marker='o')
plt.title('Compatibility Over Time - ' + USERNAME_A + " and " + USERNAME_B)
plt.xlabel('week ending')
plt.ylabel('compatibility score')
plt.legend()
plt.grid(True)
plt.xticks(end_dates)
plt.gcf().autofmt_xdate()   # tilts the date labels so they don't overlap
plt.show()



# TODO: extra considerations
# what if an artist/album/artist does eventually get tags added to it? what do? solution: add a query timestamp to na and if it has been longer than x period of time, can requery
# entries with no listen timestamp (some of Ty's)? handle how?
# entries with wrong len of foundTrack? why?
# entries with NaN album: twenty one pilots can't help falling in love & alphabet war Greenland (needed 2 seperate solutions; alphabet war skipped entirely)
# artists that have tags on the website BUT it does not work properly 
# check that the artist exists before getting toptags
# STORE dataframes for future usage/reference as well?
# edge case: those who don't have ANY or enough data over a given timespan?
# **** EXPERIMENT WITH: how to select user's top tracks? top 25% by playcount? anything with playcount > 1? select between the two based on what top % anything with playcount > 1 results in?
# ** EXPERIMENT WITH: does it make a difference for the cosine similarity computation if we divide the tagcounts by 100? does it do better with bigger number?
# pls organize this file into different files.....
# should do cleaning once and save results? should clean after collecting data?
# move user CSVs to their own folder, save dataframes to its own folder

# TODO: turn these into actual coding steps with details. what do they mean?
# DONE PI3 (expected): Fetch weighted tags for each user's most-played songs and filter out non-genre tags
# DONE PI4 (expected): Add artist-level tags as a fallback for songs with missing or very few tags, and exclude songs that still have no tags
# SORT OF DONE PI5 (advanced): Analyze why songs fail to get tags (name mismatches, obscure tracks) and add a general cleaning step that fixes the common cases for any input history, and report tag coverage by % of plays for each user

# TODO: experiment with these steps as actual coding steps. what libraries will build the appropriate vector? what do they look like ? (print them)
# DONE PI1 (basic): Build a taste vector for each user from play-count-weighted tags
# DONE PI2 (basic): Compute cosine similarity between two users and convert it to a percentage

# TODO: NEXT STEPS (11/17)
# 1. (DONE) integrate all 3 tag types into calculations
# 2. PI4 (expected): Output the top shared tags and artists that drive AN INDIVIDUAL user's score -> how to seperate between users?
# 3. # PI3 (expected): Add time decay so recent plays count more, and compute the vector at any chosen date
# 4. PI5 (advanced): Weight each tag by how rare it is across songs, and each artist by how few listeners it has (shared niche taste counts for more than shared mainstream taste)
# 5. Experiment with: 
# euclidean/manhattan distance if absolute differences matter: sklearn.metrics.pairwise.euclidean_distances(X)[0, 1] (lower = more similar, so you’d convert it to a similarity yourself)
# weighted jaccard (sum of min / sum of max per tag) if you want something that explicitly punishes value gaps and is bounded 0 to 1


#notes: 
# Traceback (most recent call last):
#   File "C:\Users\fluffyponyy\Documents\UVic\CSC 475\csc-475-music-compatibility\lastfm-api.py", line 270, in <module>
#   File "C:\Users\fluffyponyy\Documents\UVic\CSC 475\csc-475-music-compatibility\lastfm-api.py", line 129, in create_user_dataframe
#     gotTrackTags = True
# sqlite3.IntegrityError: NOT NULL constraint failed: TRACK.AlbumName