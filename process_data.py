from sklearn.feature_extraction import DictVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np
from cleaning import clean_tags
import math

GLOBAL_MIN_LISTENERS = 1
GLOBAL_MAX_LISTENERS = 8_500_000   # Radiohead's amount of listeners on Last.fm (> Taylor Swift!)

'''
Return names of the top n tags by highest share of cosine similarity score
Return format is a list of tag names
'''
def top_contributing_tags(vec, X, n=10):
    a, b = X[0].toarray().ravel(), X[1].toarray().ravel()
    contrib = a * b / (np.linalg.norm(a) * np.linalg.norm(b))
    names = vec.get_feature_names_out()
    order = np.argsort(contrib)[::-1][:n]
    return [names[i] for i in order if contrib[i] > 0]

'''
Calculate the popularity weighting of an artist by normalizing their # of listeners compared to the global min/max values
Scale: 0 = most popular artist, 1 = least popular
'''
def pop_weight(listeners, lowest, highest):
    if highest <= lowest: return 1.0
    lo, hi = math.log(max(lowest, 1)), math.log(highest)
    w = 1 - (math.log(max(listeners, 1)) - lo) / (hi - lo)
    return 0.1 + 0.9 * w   # so the most popular artist isn't deleted outright

'''
Given a list of one user's tags, weight each tag appropriately by optionally passed weights
Return a dictionary of only unique tags, sorted from highest to lowest overall weighted score
Weighted score is an arbitrary value based on playcount (# of times a track is encountered in the loop), 
API value "count" (strength of association with a track/album/artist), and custom weight w
'''
def get_top_tags(tags, lowest_popularity=GLOBAL_MIN_LISTENERS, highest_popularity=GLOBAL_MAX_LISTENERS, weight=1.0, listeners=None):
    unique_tags_by_count = {}

    for i, row in enumerate(tags):
        w = weight * (pop_weight(listeners[i], lowest_popularity, highest_popularity) if listeners is not None else 1)
        for pair in row:
            tagname = pair["name"]
            tagcount = pair["count"] # From Last.FM API: 0-100 value that proportionally accounts for how often a tag is applied to an item
            if tagname in unique_tags_by_count.keys():
                unique_tags_by_count[tagname] += tagcount * w   # add to existing tag score so that 
            else:
                unique_tags_by_count[tagname] = tagcount * w

    return dict(sorted(unique_tags_by_count.items(), key=lambda item: item[1], reverse=True),)

'''
Extract top percent of tracks by playcount
Assumes dataframe is already sorted with highest playcount tracks at the start
'''
def get_top_percentile(df,percent):
    start = 0
    end = int(len(df)*percent)
    return df.iloc[start:end]

'''
From two user dictionaries of tags, compute and return their similarity score (0 to 1 cosine similarity -> 0-100% percentage)
Also computes top (10) tags that contribute to that score 
'''
def print_compatibility_and_top_tags(a_dict, b_dict):
    # DictVectorizer turns both dictionaries into vectors with the same feature columns, using the union of their keys.
    # A feature’s dictionary value is placed in its column, and a missing feature is treated as 0.
    # cosine_similarity(X)[0, 1] then compares the two vectors’ patterns of values, producing a score from 0 to 1 when all values are nonnegative
    # DictVectorizer creates one shared feature space for both rows and treats absent features as zero.

    vec = DictVectorizer(sparse=True)
    X = vec.fit_transform([a_dict, b_dict])

    similarity = cosine_similarity(X)[0, 1]
    print(f"Similarity score: {"{:.2f}".format(similarity*100)}%")

    print("Top 10 tags between two users: ")
    tags = top_contributing_tags(vec, X)
    print(tags)

    return similarity, tags

'''
Combine a track's artist, album and track tags into one dict of key:tag, value:score
'''
def track_tag_dict(row, type_weights):
    tags = {}
    for tag_type, weight in type_weights.items():
        scores = get_top_tags([row[f"{tag_type}_tags"]], weight=weight)
        for tag, score in scores.items():
            tags[tag.lower()] = tags.get(tag.lower(), 0) + score
    return tags

'''
Create a playlist of top tracks between two users by similarity to target (top shared) tags
Returns top n matching tracks sorted by similarity score, plus playcount by each user
'''
def create_playlist(user_a_top_tracks, user_b_top_tracks, target_tags, type_weights, n=20):
    # manually proceed through cleaning process; yes, repetitive as it's done in lastfm-api.py
    user_a_top_tracks["track_tags"] = clean_tags(user_a_top_tracks, "track_tags")
    user_a_top_tracks["artist_tags"] = clean_tags(user_a_top_tracks, "artist_tags")
    user_a_top_tracks["album_tags"] = clean_tags(user_a_top_tracks, "album_tags")

    user_b_top_tracks["track_tags"] = clean_tags(user_b_top_tracks, "track_tags")
    user_b_top_tracks["artist_tags"] = clean_tags(user_b_top_tracks, "artist_tags")
    user_b_top_tracks["album_tags"] = clean_tags(user_b_top_tracks, "album_tags")

    key = ["artist", "album", "track"]
    both = user_a_top_tracks.merge(user_b_top_tracks[key + ["playcount"]], on=key, suffixes=("_a", "_b")) # merge on exact tracks shared between users
    if both.empty: return both

    both["tag_dict"] = both.apply(track_tag_dict, axis=1, type_weights=type_weights) # create one tag dict 
    both = both[both["tag_dict"].apply(len) > 0].copy() # remove tracks without tags
    if both.empty: return both # do not make a playlist if no shared tracks

    # create target dictionary: shared tags are ordered by most significant, so give each tag a score based on its position in list
    target = {tag: 1 / rank for rank, tag in enumerate(target_tags, start=1)}

    # cosine similarity of every track to the target
    vec = DictVectorizer(sparse=True)
    X = vec.fit_transform(list(both["tag_dict"]) + [target])
    both["similarity"] = cosine_similarity(X[:-1], X[-1])[:, 0]

    # best match first, ties go to the track both users play more
    both["min_playcount"] = both[["playcount_a", "playcount_b"]].min(axis=1)
    both = both.sort_values(["similarity", "min_playcount"], ascending=False) # sort based on similarity, if they happen to tie, playcount
    return both[key + ["similarity", "playcount_a", "playcount_b"]].head(n)

'''
Print playlist of tracks, including playcounts over given timespan by both users.
'''
def print_playlist(playlist, title="PLAYLIST"):
    if playlist is None or playlist.empty:
        print("No shared tracks.")
        return

    line = "=" * 70
    print(f"\n{line}\n {title}  ({len(playlist)} tracks)\n{line}")
    for rank, row in enumerate(playlist.itertuples(), start=1):
        print(f"{rank:>2}. {row.track}")
        print(f" by {row.artist}  -  on {row.album}")
        print(f"    plays: A {row.playcount_a}, B {row.playcount_b}")
    print(f"{line}\n")