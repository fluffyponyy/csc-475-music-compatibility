# my files
from generate_user_data import create_both_dataframes, convert_2_date
from cleaning import clean_tags
from process_data import print_compatibility_and_top_tags, get_top_tags, get_top_percentile, create_playlist, print_playlist

import matplotlib.pyplot as plt
import datetime
import pandas as pd
import sys

USERNAME_A = "fluffyponyy"
USERNAME_B = "mashcake"

# CSV files from https://benjaminbenben.com/lastfm-to-csv/

# time duration to compare both users to
DATE_START_STR = "1 Jan 2026, 00:00"
DATE_END_STR = "1 Oct 2026, 23:59"

OVER_TIME = False # true: graph of the score at each FREQUENCY checkpoint (CUMULATIVE applies)
                 # false: one score for the whole DATE_START..DATE_END period, plus shared tags and a 20 song playlist
CUMULATIVE = False # if set to true: each checkpoint's score will include the data from the previous checkpoint as well
FREQUENCY = "weekly" # options: monthly, weekly, daily

user_a_df, user_b_df = create_both_dataframes(USERNAME_A, USERNAME_B, convert_2_date(DATE_START_STR), convert_2_date(DATE_END_STR))


# ---------- config ----------
# the 2 "top tracks" techniques from your comments, add more by adding a lambda
FILTERS = {
    "playcount>0": lambda df: df[df['playcount'] > 0],
    "playcount>1": lambda df: df[df['playcount'] > 1],
    "playcount>2": lambda df: df[df['playcount'] > 2],
    "playcount>3": lambda df: df[df['playcount'] > 3],
    "top_25pct": lambda df: get_top_percentile(df, 0.25),
}
TRACK_FILTER = "playcount>3"

TAG_TYPES = ["album", "track", "artist"]
TYPE_WEIGHTS = {"artist": 1.0, "album": 0.5, "track": 0.15}

# each entry = one compatibility score
# weights=None -> all tag types lumped together equally, otherwise weighted per type
METHODS = {
    "unweighted":                {"weights": None,         "popularity": False},
    "weighted":                  {"weights": TYPE_WEIGHTS, "popularity": False},
    "weighted, popularity":      {"weights": TYPE_WEIGHTS, "popularity": True},
}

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
top_contributing_tags = []
a_top_dict = {}
b_top_dict = {}
date_constant = datetime.timedelta(7) # default to weekly
if FREQUENCY == "daily":
    date_constant = datetime.timedelta(1)
elif FREQUENCY == "monthly":
    date_constant = datetime.timedelta(30) #TODO: proper per-month like june etc

if not OVER_TIME:
    date_constant = convert_2_date(DATE_END_STR) - start_date   # one window = the whole period
    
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
    a_top_dict = a_top
    b_top_dict = b_top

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

        print(name)
        results[name], contributing_tags = print_compatibility_and_top_tags(a_dict, b_dict)
    
    if results is None:
        print(f"skipping window ending {end_dates[-1]}: no tags", file=sys.stderr)
        end_dates.pop()
        continue
    all_results.append(results)
if not OVER_TIME:
    if not all_results: sys.exit("nothing left in that period after filtering")
    a_dict = build_tag_dict(a_top_dict, a_tags, TYPE_WEIGHTS, None)
    b_dict = build_tag_dict(b_top_dict, b_tags, TYPE_WEIGHTS, None)
    score, shared = print_compatibility_and_top_tags(a_dict, b_dict)
    print("shared tags:", shared)
    playlist = create_playlist(a_top_dict.copy(), b_top_dict.copy(), shared, TYPE_WEIGHTS)
    print_playlist(playlist, f"{USERNAME_A} x {USERNAME_B} (score {score:.3f})")
    sys.exit()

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


# TODO: NEXT STEPS
# 2. PI4 (expected): Output the top shared ARTISTS that drive AN INDIVIDUAL user's score?
# 3. # PI3 (expected): Add time decay so recent plays count more
# 4. PI5 (advanced): Weight each tag by how rare it is across songs
# 5. Experiment with: 
# euclidean/manhattan distance if absolute differences matter: sklearn.metrics.pairwise.euclidean_distances(X)[0, 1] (lower = more similar, so you’d convert it to a similarity yourself)
# weighted jaccard (sum of min / sum of max per tag) if you want something that explicitly punishes value gaps and is bounded 0 to 1

# (ONLY FOR REPORT/presentation?) PI2 (basic): Compare the overall score with Last.fm's compatibility percentage for a small set of user pairs
# PI3 (expected): Test whether first-half similarity predicts second-half listening overlap (note: the time period selected should be relatively small to account for taste potentially changing over the long term)
# PI4 (advanced): Break each compatibility score down into per-artist contributions, and use the breakdown to identify which artists are most significant to the pair's compatibility