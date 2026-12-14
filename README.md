# CSC 475 Project: Music Compatibility Over Time

## Usage

Pre-requisities:
- Last.FM user listening history CSVs downloaded and kept in a /users subfolder 
- Execute database-setup.py & temp_add_indexes.py (second one adds an index to increase runtime) to create local database
- A .env file with 'KEY' representing an API key, and 'USERNAME' representing the user. Note that you need a Last.FM pro account to have an API key.

1. Set the variables defined and documented at the top of lastfm-api.py.
Example:
```python
    USERNAME_A = "fluffyponyy"
    USERNAME_B = "devanasson"

    DATE_START_STR = "1 Jan 2026, 00:00"
    DATE_END_STR = "1 Oct 2026, 23:59"

    OVER_TIME = False                
    CUMULATIVE = False                   
    FREQUENCY = "weekly"                 # options: monthly, weekly, daily

    TRACK_FILTER = "playcount>3"         # options: playcount>0, playcount>1, playcount>2, playcount>3, top_25pct, top_50pct
```
2. Run `lastfm-api.py`
3. If successful, folder `outputs` should have been created containing a .txt of score results and potentially a graph image if graphing scores over time.


## Implementation

1. Over the selected date range, parse the user's listening history CSV and convert it into a dataframe.
    - Each unique track becomes one row in the dataframe
    - "Playcount" column increments each time the track appears
    - The Last.FM API is queried for artist, track, and album tags and the artist's # of listeners, *unless* the artist, track, or album is found in a locally stored database
    - Save as a pickle file, and if a user's pickle file over that date range exists, just re-use it. (mainly because I had a lot of repeated computations while testing.)

2. Filter & clean tracks
    - Filter (optionally) so that only a slice of a user's tracks are considered; filters such as top 25% by playcount, or playcount > 2 can be selected
    - Clean track tags so that bad tags are removed and other tags are simplified (i.e spaces, hyphens removed)

3. Create a dictionary of weighted tags for each user
    - Weight each tag type based on frequency of appearance (1.0 artist,)
    - Weight each tag based on the popularity of the artist (log-scale, relative to most-listened to )
    - Incorporate the "count" value ascribed to each tag from Last.FM's API to weight each tag further (higher count = more relevant to item = higher score added to tag's score)

4. Vectorize and compute compatibility
    - Use DictVectorizer on both user's weighted tag dictionaries
    - Compute cosine compatibility between vectors; score from 0-1 is interpreted as a compatibility score "percentage" with 1 as 100%

5. Output result
    - If OVER_TIME is set to false:
        - Compute one similarity score over the selected date range
        - Output a list of top shared tags, based on how much each tag contributes to cosine similarity.
        - Compute a playlist of tracks using their shared tag list, composed of tracks from the two user's listening histories. Does not output anything if the users do not share any songs.
    - If OVER_TIME is set to true:
        - If CUMULATIVE is set to true:
            - Graph the 2 user's compatibility over time, with each checkpoint including the tracks from the previous one
        - If CUMULATIVE is set to false:
            - Graph the 2 user's compatibility over time, with each checkpoint being independent of each other
        - Can set checkpoints as being daily, weekly, or monthly

## Potential Improvements
- Adding time decay to OVER_TIME = false outputs
- If two users do not share any songs, outputting a playlist of tracks that one of them has listened to and that most matches the taste vector
- Adding UI to make usage way simpler