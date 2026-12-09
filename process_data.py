from sklearn.feature_extraction import DictVectorizer
from sklearn.metrics.pairwise import cosine_similarity

GLOBAL_MIN_LISTENERS = 1
GLOBAL_MAX_LISTENERS = 8_500_000   # Radiohead's amount of listeners (> Taylor Swift)

'''
DOCSTRING!!
'''
def pop_weight(listeners, lowest, highest):
    # 0 = most popular artist, 1 = least popular
    return 1 - (listeners - lowest) / (highest - lowest)

'''
DOCSTRING!!
'''
def get_top_tags(tags,  lowest_popularity=GLOBAL_MIN_LISTENERS, highest_popularity=GLOBAL_MAX_LISTENERS, weight=1.0, listeners=None):
    unique_tags_by_count = {}

    for i, row in enumerate(tags):
        w = weight * (pop_weight(listeners[i], lowest_popularity, highest_popularity) if listeners is not None else 1)
        for pair in row:
            tagname = pair["name"]
            tagcount = pair["count"]

            if tagname in unique_tags_by_count.keys():
                unique_tags_by_count[tagname] += (tagcount / 100) * w
            else:
                unique_tags_by_count[tagname] = (tagcount / 100) * w

    return dict(sorted(unique_tags_by_count.items(), key=lambda item: item[1], reverse=True),)

'''
DOCSTRING!!
'''
def get_top_percentile(df,percent):

    start = 0
    end = int(len(df)*percent)

    return df.iloc[start:end]

'''
DOCSTRING!!
'''
def print_compatibility_and_top_tags(a_dict, b_dict):
    # Duckduckgo AI summary:
    # DictVectorizer turns both dictionaries into vectors with the same feature columns, using the union of their keys.
    # A feature’s dictionary value is placed in its column, and a missing feature is treated as 0.
    # cosine_similarity(X)[0, 1] then compares the two vectors’ patterns of values, producing a score from 0 to 1 when all values are nonnegative

    #DictVectorizer creates one shared feature space for both rows and treats absent features as zero.
    #You don’t need to manually add missing keys to either dictionary.
    # Make both dictionaries use the union of their feature names, filling missing features with 0

    vec = DictVectorizer(sparse=True) # probably better to use sparse=True as most people will not have that many things in common?

    X = vec.fit_transform([a_dict, b_dict])

    print("vectors")
    print(X)

    similarity = cosine_similarity(X)[0, 1]
    print(similarity)
    print("top 10 tags")
    print(list(a_dict.items())[:10])
    print(list(b_dict.items())[:10])
    return similarity