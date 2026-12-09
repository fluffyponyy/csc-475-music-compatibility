# my files
from generate_user_data import create_both_dataframes
from cleaning import clean_tags
from process_data import print_compatibility_and_top_tags

import numpy as np
import matplotlib.pyplot as plt

USERNAME_A = "fluffyponyy"
USERNAME_B = "devanasson"

# CSV files from https://benjaminbenben.com/lastfm-to-csv/

# number of seconds between api calls
RATE_LIMIT = 0.2

# time duration to compare both users to
# date_end_str = "27 Oct 2026, 23:59"

DATE_START_STR = "1 Oct 2024, 00:00"
DATE_END_STR = "30 Dec 2024, 23:59"

CUMULATIVE = False # if set to true: each checkpoint's score will include the data from the previous checkpoint as well
FREQUENCY = "weekly" # options: monthly, weekly, daily

create_both_dataframes(USERNAME_A, USERNAME_B, DATE_START_STR, DATE_END_STR)


print(f" -------- TOP TRACKS - PLAYCOUNT > 1 -------")
a_playcount = user_a_tracks_with_counter[user_a_tracks_with_counter['playcount'] > 2]
a_playcount.sort_values("playcount", ascending=False, inplace=True)
# print(a_playcount[['track', 'artist', 'playcount']])

a_album_tags = clean_tags(a_playcount, "album_tags")
a_track_tags = clean_tags(a_playcount, "track_tags")
a_artist_tags = clean_tags(a_playcount, "artist_tags")

# Weight artist, track, and album equally
sum_of_tags_a = a_album_tags+a_track_tags+a_artist_tags
print(sum_of_tags_a)
#for unweighted
a_dict = get_top_tags(sum_of_tags_a)

#for weighted
a_dict_top_album = get_top_tags(a_album_tags, weight=0.5)
a_dict_top_artist = get_top_tags(a_artist_tags)
a_dict_top_tracks = get_top_tags(a_track_tags, weight=0.15)

combined = {}
for d in (a_dict_top_artist, a_dict_top_album, a_dict_top_tracks):
    for tag, v in d.items():
        combined[tag] = combined.get(tag, 0) + v

a_dict_weighted = dict(sorted(combined.items(), key=lambda kv: kv[1], reverse=True))

print("FINAL dict for user A: ----------------------------------")
print(a_dict)
print("---------------------------------------")
b_playcount = user_b_tracks_with_counter[user_b_tracks_with_counter['playcount'] > 2]
b_playcount.sort_values("playcount", ascending=False, inplace=True)
# print(b_playcount[['track', 'artist', 'playcount']])

b_album_tags = clean_tags(b_playcount, "album_tags")
b_track_tags = clean_tags(b_playcount, "track_tags")
b_artist_tags = clean_tags(b_playcount, "artist_tags")

# Weight artist, track, and album equally
sum_of_tags_b = b_album_tags+b_track_tags+b_artist_tags
print(sum_of_tags_b)
b_dict = get_top_tags(sum_of_tags_b)

#for weighted
b_dict_top_album = get_top_tags(b_album_tags, weight=0.5)     
b_dict_top_artist = get_top_tags(b_artist_tags)
b_dict_top_tracks = get_top_tags(b_track_tags, weight=0.15)   

combined = {}                                                  
for d in (b_dict_top_artist, b_dict_top_album, b_dict_top_tracks):  
    for tag, v in d.items():                                   
        combined[tag] = combined.get(tag, 0) + v              

b_dict_weighted = dict(sorted(combined.items(), key=lambda kv: kv[1], reverse=True))  # already there

print("FINAL dict for user B: ----------------------------------")
print(b_dict)

print("normalized dicts")
print(a_dict_weighted)
print(b_dict_weighted)

# Adding popularity weighting:

# lowest amount of listeners between BOTH user's artists
least_popular_a_artist = a_playcount['artist_listeners'].min()
least_popular_b_artist = b_playcount['artist_listeners'].min()
lowest = min(least_popular_a_artist, least_popular_b_artist)
# highest amount of listeners between BOTH user's artists
most_popular_a_artist = a_playcount['artist_listeners'].max()
most_popular_b_artist = b_playcount['artist_listeners'].max()
highest = max(most_popular_a_artist, most_popular_b_artist)

# listeners per row, same order as the tag lists
a_listeners = a_playcount['artist_listeners'].tolist()
a_album_listeners  = a_listeners
a_track_listeners  = a_listeners
a_artist_listeners = a_listeners
sum_listeners_a = a_album_listeners + a_track_listeners + a_artist_listeners

sum_of_tags_a = a_album_tags + a_track_tags + a_artist_tags
a_dict_pop = get_top_tags(sum_of_tags_a, lowest, highest, 1.0, sum_listeners_a)

a_dict_pop_top_album  = get_top_tags(a_album_tags,  lowest, highest, 0.5,  a_album_listeners)
a_dict_pop_top_artist = get_top_tags(a_artist_tags, lowest, highest, 1.0,  a_artist_listeners)
a_dict_pop_top_tracks = get_top_tags(a_track_tags,  lowest, highest, 0.15, a_track_listeners)

combined = {}
for d in (a_dict_pop_top_artist, a_dict_pop_top_album, a_dict_pop_top_tracks):
    for tag, v in d.items():
        combined[tag] = combined.get(tag, 0) + v

a_dict_pop_weighted = dict(sorted(combined.items(), key=lambda kv: kv[1], reverse=True))

# listeners per row, same order as the tag lists
b_listeners = b_playcount['artist_listeners'].tolist()
b_album_listeners  = b_listeners
b_track_listeners  = b_listeners
b_artist_listeners = b_listeners
sum_listeners_b = b_album_listeners + b_track_listeners + b_artist_listeners

sum_of_tags_b = b_album_tags + b_track_tags + b_artist_tags
b_dict_pop = get_top_tags(sum_of_tags_b, lowest, highest, 1.0, sum_listeners_b)

b_dict_pop_top_album  = get_top_tags(b_album_tags,  lowest, highest, 0.5,  b_album_listeners)
b_dict_pop_top_artist = get_top_tags(b_artist_tags, lowest, highest, 1.0,  b_artist_listeners)
b_dict_pop_top_tracks = get_top_tags(b_track_tags,  lowest, highest, 0.15, b_track_listeners)

combined = {}
for d in (b_dict_pop_top_artist, b_dict_pop_top_album, b_dict_pop_top_tracks):
    for tag, v in d.items():
        combined[tag] = combined.get(tag, 0) + v

b_dict_pop_weighted = dict(sorted(combined.items(), key=lambda kv: kv[1], reverse=True))


print('unweighted')
raw_compatibility = print_compatibility_and_top_tags(a_dict, b_dict)
print('weighted')
weighted_by_type_compatibility = print_compatibility_and_top_tags(a_dict_weighted, b_dict_weighted)
print('weighted, with popularity')
weighted_plus_popularity_compatibility = print_compatibility_and_top_tags(a_dict_pop_weighted, b_dict_pop_weighted)


# Create a line plot
# x = date checkpoints
# y = caculated 
# seperate lines: different types of compatibility measuring methods
plt.plot(0, (raw_compatibility, weighted_by_type_compatibility, weighted_plus_popularity_compatibility), label='compatibility', color='blue', linestyle='--')
plt.title('Compatibility Over Time - ' + USERNAME_A + " and " + USERNAME_B)
plt.xlabel('time')
plt.ylabel('compatibility score')
plt.legend()
plt.grid(True)
plt.show()


# print(f" -------- TOP TRACKS - TOP 25% BY PLAYCOUNT -------")
# user_a_tracks_with_counter.sort_values("playcount", ascending=False, inplace=True)
# user_a_tracks_with_counter = get_top_percentile(user_a_tracks_with_counter,0.25)
# print(user_a_tracks_with_counter[['track', 'artist', 'playcount']])
# print("---------------------------------------")
# user_b_tracks_with_counter.sort_values("playcount", ascending=False, inplace=True)
# user_b_tracks_with_counter = get_top_percentile(user_b_tracks_with_counter,0.25)
# print(user_b_tracks_with_counter[['track', 'artist', 'playcount']])

# print(f" -------- TOP ALBUM TAGS -------")
# print(get_top_tags(user_a_tracks_with_counter, "album_tags"))
# print("---------------------------------------")
# print(get_top_tags(user_b_tracks_with_counter, "album_tags"))

# print(f" -------- TOP ARTIST TAGS -------")
# print(get_top_tags(user_a_tracks_with_counter, "artist_tags"))
# print("---------------------------------------")
# print(get_top_tags(user_b_tracks_with_counter, "artist_tags"))

# extra: prioritize artist > album > track
# HOW: report tag coverage by % of plays for each user ?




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