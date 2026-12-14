from datetime import datetime
import requests
import pandas as pd
import time
import json
import sqlite3
from pathlib import Path

import os
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv('KEY')
USER_AGENT = os.getenv('USERNAME')

# number of seconds between api calls
RATE_LIMIT = 0.2

# reuse the same session
session = requests.Session()

'''
Creates and returns path for user dataframe for a certain date range. 
'''
def df_path(user, date_start, date_end):
    name = f'{user}-dataframe-{date_start}-{date_end}.pkl'.replace(" ", "").replace(":", "_")
    return Path("dataframes") / name

'''
Opens user dataframe from pickle.
'''
def load_user_dataframe(path):
    return pd.read_pickle(path)

'''
Convert the Last.FM listening history CSV timestamps into datetime objects.
'''
def convert_2_date(timestamp: str):
    return datetime.strptime(timestamp, "%d %b %Y, %H:%M")

'''
Used for printting JSON objects (debugging).
'''
def jprint(obj):
    # create a formatted string of the Python JSON object
    text = json.dumps(obj, sort_keys=True, indent=4)
    print(text)

'''
Sends a payload along with the global API key to Last.FM's API and returns a response.
'''
def lastfm_get(payload):
    # define headers and URL
    headers = {'user-agent': USER_AGENT}
    url = 'https://ws.audioscrobbler.com/2.0/'

    # Add API key and format to the payload
    payload['api_key'] = API_KEY
    payload['format'] = 'json'

    response = session.get(url, headers=headers, params=payload)
    return response

'''
Creates and sends payload; prints errors in case of JSON failure or request failure.
'''
def lastfm_tag_request(tag_type, method, item):
    params = {
        'method': f'{tag_type}.{method}',
        'artist': item["artist"],
        'user': USER_AGENT
    }
    if tag_type != "artist": params[tag_type] = item[tag_type]
    r = lastfm_get(params)
    time.sleep(RATE_LIMIT)

    try:
        j = r.json()
    except ValueError:
        print(f"ERROR json decode failed: status={r.status_code} body={r.text[:200]!r} item={item}")
        return None
    
    # last.fm sends errors back as {"error": <code>, "message": "..."}
    if "error" in j:
        print(f"ERROR: {tag_type} request failed ({j['message']}) on album {item["album"]}  by {item["artist"]}; skipping track {item["track"]} entirely")
        return None

    return j

'''
Opens and parses the listening history CSVs.
Creates empty dataframes for two users and returns filled dataframes of tracks, with tags and playcount.
'''
def create_both_dataframes(user_a, user_b, start, end):
    # get usera track file
    username_a_tracks= pd.read_csv(f'users/{user_a}.csv')
    username_a_tracks.columns = ["artist", "album", "track", "timestamp"]

    # get userb track file
    username_b_tracks= pd.read_csv(f'users/{user_b}.csv')
    username_b_tracks.columns = ["artist", "album", "track", "timestamp"]

    # The user dataframe we are going to use for vector calculations later; all tracks are expected to be UNIQUE & timestamps are from most recent play -> end of date
    user_a_tracks_with_counter = pd.DataFrame(columns=['artist', 'album', 'track', 'timestamps', 'playcount', 'artist_tags', 'album_tags', 'track_tags', 'artist_playcount', 'artist_listeners'])
    user_b_tracks_with_counter = pd.DataFrame(columns=['artist', 'album', 'track', 'timestamps', 'playcount', 'artist_tags', 'album_tags', 'track_tags', 'artist_playcount', 'artist_listeners'])
    
    user_a_df = create_user_dataframe(username_a_tracks, user_a_tracks_with_counter, user_a, start, end)
    user_b_df = create_user_dataframe(username_b_tracks, user_b_tracks_with_counter, user_b, start, end)

    return user_a_df, user_b_df

'''
From Last.FM API's JSON response, extract the list of top tags.
'''
def parse_tags(j):
    tag_list = j['toptags']['tag']
    return (str(tag_list),) if len(tag_list) > 0 else None

'''
From Last.FM API's JSON response, extract an artist's listener count. 
'''
def parse_pop(j):
    stats = j['artist']['stats']
    return (stats['playcount'], stats['listeners'])

# per-tag_type differences: table queries, insert sql, which item keys identify the row,
# which last.fm api prefix + method to call, how to pull the values out of the json, data column
TAG_INFO = {
    "track": {
        "select": "select * from TRACK where Name=? and AlbumName=? and ArtistName=?",
        "insert": "insert into TRACK (Name, AlbumName, ArtistName, Tags) VALUES (?, ?, ?, ?)",
        "keys": ["track", "album", "artist"],
        "api": "track",
        "method": "getTopTags",
        "parse": parse_tags,
        "col": 3,
    },
    "album": {
        "select": "select * from ALBUM where Name=? and ArtistName=?",
        "insert": "insert into ALBUM (Name, ArtistName, Tags) VALUES (?, ?, ?)",
        "keys": ["album", "artist"],
        "api": "album",
        "method": "getTopTags",
        "parse": parse_tags,
        "col": 2,
    },
    "artist": {
        "select": "select * from ARTIST where Name=?",
        "insert": "insert into ARTIST (Name, Tags) VALUES (?, ?)",
        "keys": ["artist"],
        "api": "artist",
        "method": "getTopTags",
        "parse": parse_tags,
        "col": 1,
    },
    "pop": {
        "select": "select * from ARTIST_POP where Name=?",
        "insert": "insert into ARTIST_POP (Name, Plays, Listeners) VALUES (?, ?, ?)",
        "keys": ["artist"],
        "api": "artist",
        "method": "getInfo",
        "parse": parse_pop,
        "col": 1,
    },
}


CACHE = {}

'''
Ensure a CSV row is not empty.
'''
def clean(v):
    return "na" if v is None or (isinstance(v, float) and v != v) else v

'''
Acquire tags, if they exist, for a given CSV row for a given desired tag_type (track/album/artist).
'''
def got_tags(tag_type, item, cursor):
    info = TAG_INFO[tag_type]
    gotTags = False

    ids = [clean(item[key]) for key in info["keys"]]
    key = (tag_type, *ids)
    if key in CACHE: return CACHE[key]

    cursor.execute(info["select"], tuple(ids))
    found = cursor.fetchall()

    if not found:
        j = lastfm_tag_request(info["api"], info["method"], item)
        if j is None:
            CACHE[key] = None
            return None

        values = info["parse"](j)

        hasTags = values is not None

        if hasTags:
            cursor.execute(info["insert"], (*ids, *values))
            found = [(*ids, *values)]
            gotTags = True
        else:
            cursor.execute(info["insert"], (*ids, "na"))

    elif found[0][info["col"]] == "na":
        gotTags = False #do not change val

    else:
        #print("found in database!")
        gotTags = True

    CACHE[key] = (found, gotTags) # store in local cache for faster future parsing of the same item
    return CACHE[key]

'''
Iterates over the relevant date and for each track in a user's listening history, queries the API or pulls from local database.
Constructs one row per unique track that includes the track, album, and artist tags associated with it.
Updates local database with queried information and saves user's dataframe to a pickle file.
'''
def create_user_dataframe(user_tracks, user_dataframe, user, DATE_START, DATE_END):

    path = df_path(user, DATE_START, DATE_END)
    if path.exists():
        print("user csv already exists")
        return load_user_dataframe(path)

    # connect to sqlite3 database
    sqliteConnection = sqlite3.connect('lastfm-tags.db')
    cursor = sqliteConnection.cursor()

    rows = {}   # (artist, album, track) -> row dict, turned into the dataframe once at the end

    ts_col = pd.to_datetime(user_tracks["timestamp"], format="%d %b %Y, %H:%M", errors="coerce")
    user_tracks = user_tracks[(ts_col > DATE_START) & (ts_col < DATE_END)]

    for q, item in user_tracks.iterrows():
        gotTrackTags = False
        gotArtistTags = False
        gotAlbumTags = False

        if(type(item["timestamp"]) is not str):
            # print(f"this item is wrong: {item}")
            continue

        ts = convert_2_date(item["timestamp"])   # parse once per row

        if ts > DATE_START and ts < DATE_END:
            result = got_tags("track", item, cursor)
            if result is None: continue
            foundTrack, gotTrackTags = result

            # look for album tags in 100% of cases
            result = got_tags("album", item, cursor)
            if result is None: continue
            foundAlbum, gotAlbumTags = result

            # look for artist tags in 100% of cases
            result = got_tags("artist", item, cursor)
            if result is None: continue
            foundArtist, gotArtistTags = result

            # look for already-saved artist popularity:
            result = got_tags("pop", item, cursor)
            if result is None: continue
            foundArtistPop, _ = result
            foundArtistPop = foundArtistPop[0][1:]

            if gotArtistTags or gotAlbumTags or gotTrackTags:
                row_key = (item["artist"], item["album"], item["track"])

                if row_key not in rows:
                    rows[row_key] = {
                        "artist": item["artist"],
                        "album": item["album"],
                        "track": item["track"],
                        "timestamps": [ts],
                        "playcount": 1,
                        "artist_tags": [] if not gotArtistTags or len(foundArtist[0]) < 2 else foundArtist[0][1],
                        "album_tags": [] if not gotAlbumTags or len(foundAlbum[0]) < 3 else foundAlbum[0][2],
                        "track_tags": [] if not gotTrackTags or len(foundTrack[0]) < 4 else foundTrack[0][3],
                        "artist_playcount": int(foundArtistPop[0]),
                        "artist_listeners": int(foundArtistPop[1])
                    }
                else:
                    rows[row_key]["playcount"] += 1
                    rows[row_key]["timestamps"].append(ts)

    # build the dataframe once, same columns as the one that was passed in
    user_dataframe = pd.DataFrame(list(rows.values()), columns=user_dataframe.columns)

    user_dataframe.to_pickle(path)

    sqliteConnection.commit()
    sqliteConnection.close()
    return user_dataframe