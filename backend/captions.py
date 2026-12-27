def group_words(words,style="standard"):
    """Groups preserve original word timestamps and phrase boundaries."""
    limit=4 if style=="punch" else 6
    groups=[];group=[]
    for word in words:
        if group and (len(group)>=limit or word.start-group[-1].end>.36 or
            len(" ".join(w.word for w in group))+len(word.word)>36 or group[-1].word.rstrip().endswith((".", "?", "!"))):
            groups.append(group);group=[]
        group.append(word)
    if group:groups.append(group)
    return groups
