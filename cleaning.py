import ast
import re

bad_tags = ["album", "albums", "best", "great", "greatest", "worst",
            "vinyl", "boxset", "own", "digital", "eps", "aoty", "fav", 
            "favorite", "favourite", "short", "currentfavorites", 
            "amazing", "songsaboutexes", "mvrrockradio", "sawthemlive", "damnedgood", "soty",
            "ilovethis", "fuckingbeautiful", "ynaayt", "dbdbdbdbdbdbdbdbdbdbdb", "jennie", "juliamofada",
            "all", "listened", "gorgeous", "tolisten", "beautiful", "spotify", "perfect", "friends", "release", "releases",
            "topcd", "cool", "fire", "good", "recommended", "recommend", "gngngngngngngngngngngn", "tiktok", "approved",
            "autotagged", "mytopsongs", "top", "to listen", "damned good", "saw them live", "my top songs", "i love this",
            "my collection", "cd collection", "mycollection", "cdcollection", "amazazing", "favourites", "favorites", "ilikethis",
            "i like this", "oooh", "ily", "mistagged", "<3", "guilty pleasure", "guilty pleasures", "guiltypleasure", "guiltypleasures"]

def parse(value):
    try:
        return ast.literal_eval(value) if isinstance(value, str) else value
    except (ValueError, SyntaxError):
        return value  # keep the original string

def clean_tags(user_dataframe, tag_column_name):
    tags = user_dataframe[tag_column_name].dropna().apply(parse)

    for idx, row in tags.items():
        newrow = []
        for pair in row:
            tag = pair["name"]
            tag = tag.strip().lower()

            # match any numbers IS THIS WORKING??
            if bool(re.fullmatch(r'\d+', tag)):
                print(f"removing tag {tag}")
                continue
            words = tag.split()
            if len(words) > 3:
                print(f"removing tag {tag}")
                continue

            # ignore spaces and hyphens and '/'
            tag = tag.replace(" ", "")
            tag = tag.replace("-", "")
            tag = tag.replace("/", "")

            if any(t in bad_tags for t in words):
                print(f"removing tag {tag}")
                continue
            #if artist name (in lowercase) = tag name, then remove
            #what about equivalences? i.e "vgm" = "video game music"
            # more stupid number include 4-5, 45, 24 first listen, country200er, country2001, mtplay, totec radio, 3-5, 1980s=80s, 00s=2000s, 1990s=90s, 1960s=60s, 1970s=70s, 1950s=50s, mygang10, 2025releases

            pair["name"] = tag
            newrow.append(pair)
        tags.at[idx] = newrow
        
    return tags
