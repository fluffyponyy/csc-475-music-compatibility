import datetime
import requests
import pandas as pd
import time
import json
import sqlite3

import os
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv('KEY')
USER_AGENT = os.getenv('USERNAME')

'''
DOCSTRING!!
'''
def convert_2_date(timestamp: str):
    return datetime.strptime(timestamp, "%d %b %Y, %H:%M")

'''
DOCSTRING!!
'''
def jprint(obj):
    # create a formatted string of the Python JSON object
    text = json.dumps(obj, sort_keys=True, indent=4)
    print(text)

'''
DOCSTRING!!
'''
def lastfm_get(payload):
    # define headers and URL
    headers = {'user-agent': USER_AGENT}
    url = 'https://ws.audioscrobbler.com/2.0/'

    # Add API key and format to the payload
    payload['api_key'] = API_KEY
    payload['format'] = 'json'

    response = requests.get(url, headers=headers, params=payload)
    return response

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

    
    user_a_df = create_user_dataframe(username_a_tracks, user_a_tracks_with_counter, user_a, start)
    user_b_df = create_user_dataframe(username_b_tracks, user_b_tracks_with_counter, user_b, end)

    return user_a_df, user_b_df

'''
DOCSTRING!!
'''
def get_popularity_info(artist):
    # TODO same as run_tags_query / got_tags
    # artist.getInfo - > listeners, plays
    r = lastfm_get({
        'method': 'artist.getInfo',
        'user': USER_AGENT,
        'artist': artist
    })
    time.sleep(RATE_LIMIT)

    # need to check if there is an error in the json first

    if "message" in r.json():
        print(f"{r.json()["message"]}")
        if "failed" in r.json()["message"]:
            print(f"failed on artist {artist}")
            return -1, -1

    playcount = r.json()['artist']['stats']['playcount']
    listeners = r.json()['artist']['stats']['listeners']

    return playcount, listeners

'''
DOCSTRING!!
'''
def run_tags_query(item):
    # TODO
    query = {
        'method': 'track.getTopTags',
        'artist': item["artist"],
        'user': USER_AGENT
    }
    r = lastfm_get()
    time.sleep(RATE_LIMIT)

'''
DOCSTRING!!
'''
def got_tags(tag_type, item):
    # TODO
    cursor.execute("select * from TRACK where Name=? and AlbumName=? and ArtistName=?", (item["track"],item["album"],item["artist"],))
    foundTrack = cursor.fetchall()

    if not foundTrack:
        #print("did not find track!")
        r = lastfm_get({
            'method': 'track.getTopTags',
            'artist': item["artist"],
            'track': item["track"],
            'user': USER_AGENT
        })
        time.sleep(RATE_LIMIT)

        if "message" in r.json() and r.json()['message'] ==  "Track not found": 
            print(f"did not find track on album {item["album"]}  by {item["artist"]}; skipping track {item["track"]} entirely")
            return None

        tag_list = r.json()['toptags']['tag']

        # jprint(tag_list)

        hasTags = len(tag_list) > 0

        if hasTags:
            sql = "insert into TRACK (Name, AlbumName, ArtistName, Tags) VALUES (?, ?, ?, ?)"
            cursor.execute(sql, (item["track"], item["album"], item["artist"], str(tag_list)))
            sqliteConnection.commit()
            foundTrack = (item["track"], item["album"], item["artist"], str(tag_list))
            gotTrackTags = True
        else:
            if (item["album"] != item["album"]): item["album"] = "na"
            sql = "insert into TRACK (Name, AlbumName, ArtistName, Tags) VALUES (?, ?, ?, ?)"
            cursor.execute(sql, (item["track"], item["album"], item["artist"], "na"))
            sqliteConnection.commit()
            
    elif foundTrack[0][3] == "na":
        #print("track has already been searched in a previous iteration and has no tags. skippin.")
        gotTrackTags = False #do not change val

    else:
        #print("found track in database! here are its tags")
        # print(foundTrack[0][3])
        gotTrackTags = True

'''
DOCSTRING!!
'''
def create_user_dataframe(user_tracks, user_dataframe, user, DATE_START, DATE_END):

    DATE_START = convert_2_date(DATE_START)
    DATE_END = convert_2_date(DATE_END)

    # connect to sqlite3 database
    sqliteConnection = sqlite3.connect('lastfm-tags.db')
    cursor = sqliteConnection.cursor()

    for q, item in user_tracks.iterrows():
        gotTrackTags = False
        gotArtistTags = False
        gotAlbumTags = False

        if(type(item["timestamp"]) is not str):
            # print(f"this item is wrong: {item}")
            continue

        
        # print(item["timestamp"])

        if convert_2_date(item["timestamp"]) > DATE_START and convert_2_date(item["timestamp"]) < DATE_END:
            cursor.execute("select * from TRACK where Name=? and AlbumName=? and ArtistName=?", (item["track"],item["album"],item["artist"],))
            foundTrack = cursor.fetchall()

            if not foundTrack:
                #print("did not find track!")
                r = lastfm_get({
                    'method': 'track.getTopTags',
                    'artist': item["artist"],
                    'track': item["track"],
                    'user': USER_AGENT
                })
                time.sleep(RATE_LIMIT)

                if "message" in r.json() and r.json()['message'] ==  "Track not found": 
                    print(f"did not find track on album {item["album"]}  by {item["artist"]}; skipping track {item["track"]} entirely")
                    continue

                tag_list = r.json()['toptags']['tag']

                # jprint(tag_list)

                hasTags = len(tag_list) > 0

                if hasTags:
                    sql = "insert into TRACK (Name, AlbumName, ArtistName, Tags) VALUES (?, ?, ?, ?)"
                    cursor.execute(sql, (item["track"], item["album"], item["artist"], str(tag_list)))
                    sqliteConnection.commit()
                    foundTrack = (item["track"], item["album"], item["artist"], str(tag_list))
                    gotTrackTags = True
                else:
                    if (item["album"] != item["album"]): item["album"] = "na"
                    sql = "insert into TRACK (Name, AlbumName, ArtistName, Tags) VALUES (?, ?, ?, ?)"
                    cursor.execute(sql, (item["track"], item["album"], item["artist"], "na"))
                    sqliteConnection.commit()
                    
            elif foundTrack[0][3] == "na":
                #print("track has already been searched in a previous iteration and has no tags. skippin.")
                gotTrackTags = False #do not change val

            else:
                #print("found track in database! here are its tags")
                # print(foundTrack[0][3])
                gotTrackTags = True

            # look for album tags in 100% of cases
            cursor.execute("select * from ALBUM where Name=? and ArtistName=?", (item["album"],item["artist"],)) 
            foundAlbum = cursor.fetchall()

            if not foundAlbum:
                # print("did not find album!")
                r = lastfm_get({
                    'method': 'album.getTopTags',
                    'artist': item["artist"],
                    'album': item["album"],
                    'user': USER_AGENT
                })
                time.sleep(RATE_LIMIT)
                if "message" in r.json() and r.json()['message'] ==  "Album not found": 
                    print(f"did not find album {item["album"]}  by {item["artist"]}; skipping track {item["track"]} entirely")
                    continue
                tag_list = r.json()['toptags']['tag']
                
                # jprint(tag_list)

                hasTags = len(tag_list) > 0

                if hasTags:
                    sql = "insert into ALBUM (Name, ArtistName, Tags) VALUES (?, ?, ?)"
                    cursor.execute(sql, (item["album"], item["artist"], str(tag_list)))
                    sqliteConnection.commit()
                    foundAlbum = (item["track"], item["album"], item["artist"], str(tag_list))
                    gotAlbumTags = True
                else:
                    sql = "insert into ALBUM (Name, ArtistName, Tags) VALUES (?, ?, ?)"
                    cursor.execute(sql, (item["album"], item["artist"], "na"))
                    sqliteConnection.commit()

            elif foundAlbum[0][2] == "na":
                # print("album has already been searched in a previous iteration and has no tags. skippin.")
                gotAlbumTags = False # do not change

            else:
                # print("found album in database! tags:")
                # print(foundAlbum[0][2])
                gotAlbumTags = True

            # look for artist tags in 100% of cases
            cursor.execute("select * from ARTIST where Name=?", (item["artist"],))
            foundArtist = cursor.fetchall()
            
            if not foundArtist:
                # print("did not find artist!")
                r = lastfm_get({
                    'method': 'artist.getTopTags',
                    'artist': item["artist"],
                    'user': USER_AGENT
                })
                
                time.sleep(RATE_LIMIT)
                # jprint(r.json())
                # print(item["artist"])

                if "message" in r.json() and "could not be found" in r.json()['message']: 
                    print(f"did not find album {item["album"]}  by {item["artist"]}; skipping track {item["track"]} entirely")
                    continue
                
                tag_list = r.json()['toptags']['tag']
                
                # jprint(tag_list)

                hasTags = len(tag_list) > 0

                if hasTags:
                    sql = "insert into ARTIST (Name, Tags) VALUES (?, ?)"
                    cursor.execute(sql, (item["artist"], str(tag_list)))
                    sqliteConnection.commit()
                    foundArtist = (item["track"], item["album"], item["artist"], str(tag_list))
                    gotArtistTags = True
                else:
                    sql = "insert into ARTIST (Name, Tags) VALUES (?, ?)"
                    cursor.execute(sql, (item["artist"], "na"))
                    sqliteConnection.commit()
            
                # once we found an artist with tags successfully, get its population info

            elif foundArtist[0][1] == "na":
                # print("artist has already been searched in a previous iteration and has no tags. skippin.")
                gotTrackTags = False

            else: 
                # print("found artist in database! tags:")
                # print(foundArtist[0][1])
                gotArtistTags = True

            # look for already-saved artist tags:
            cursor.execute("select * from ARTIST_POP where Name=?", (item["artist"],))
            foundArtistPop = cursor.fetchall()
            
            if not foundArtistPop:
                # run query
                playcount, listeners = get_popularity_info(item["artist"])

                # add them to the popularity database
                sql = "insert into ARTIST_POP (Name, Plays, Listeners) VALUES (?, ?, ?)"
                cursor.execute(sql, (item["artist"], playcount, listeners))
                sqliteConnection.commit()

                foundArtistPop = [playcount, listeners]
            else: foundArtistPop = foundArtistPop[0][1:]
        
            if gotArtistTags or gotAlbumTags or gotTrackTags:
                #print(f"NO tags found for track {item["track"]} on album {item["album"]} by {item["artist"]}; not adding anything to DF")
                # if first time in dataframe

                mask = (
                (user_dataframe["artist"] == item["artist"]) &
                (user_dataframe["album"] == item["album"]) &
                (user_dataframe["track"] == item["track"])
            )

            if not mask.any():
                user_dataframe.loc[len(user_dataframe)] = {
                    "artist": item["artist"],
                    "album": item["album"],
                    "track": item["track"],
                    "timestamps": [convert_2_date(item["timestamp"])],
                    "playcount": 1,
                    "artist_tags": [] if not gotArtistTags or len(foundArtist[0]) < 2 else foundArtist[0][1],
                    "album_tags": [] if not gotAlbumTags or len(foundAlbum[0]) < 3 else foundAlbum[0][2],
                    "track_tags": [] if not gotTrackTags or len(foundTrack[0]) < 4 else foundTrack[0][3],
                    "artist_playcount": int(foundArtistPop[0]),
                    "artist_listeners": int(foundArtistPop[1])
                }
            else:
                user_dataframe.loc[mask, "playcount"] += 1

                new_timestamp = convert_2_date(item["timestamp"])
                user_dataframe.loc[mask, "timestamps"] = (
                    user_dataframe.loc[mask, "timestamps"].apply(
                        lambda timestamps: timestamps + [new_timestamp]
                    )
                )
    user_dataframe.to_csv(f'dataframes/{user}-dataframe-{DATE_START}-{DATE_END}.csv'.replace(" ", "").replace(":", "_"), index=False)
    sqliteConnection.commit()
    sqliteConnection.close()