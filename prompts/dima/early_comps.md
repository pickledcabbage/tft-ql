We will be creating a tool for the UI called "Transitions" similar to QLToolTopComp.tsx.

This tool should have the following:
1. A multi-selector for champions just like Top Comp which lets you select multiple champions. The search name should not be API IDs. It should be just like QLToolTopComp.tsx. 
2. A multi-selector for levels 4 through 10. A user should be able to pick multiple levels.
3. A games played filter which takes in an integer number. It should start at 100.
4. When you press CTRL + Enter it should submit a query.
5. When you press CTRL + W it should focus on the champion selector.
6. The user will submit a query with a list of champions, minimum games played, and the levels select. This should to a new endpoint to be created in tft/interpreter/server.py. All of the champions passed this way should be in API IDs.
7. The data should be rendered in the UI tool in the form of a table, with the following columns: Champions in team composition, traits of the champions (just like in the Top Comp tool), average placement, and games played. The champions column should indicated which champions need to be added to form the composition, meaning they are champions that the user did not select. The columns should be sorted by average placement (avg place).
8. Dont forget to add a new enum for the new QLTool.

Here is a code snippet to pull champion composition data:
```
data = query_comps().map(ql.sub({
    "units": ql.idx("units"),
    "avg_place": ql.idx("avg_place").unary(lambda x : float(x)),
    "level": ql.idx("level").unary(lambda x : int(x)),
    "cluster": ql.idx("cluster"),
    "games": ql.idx("games").unary(lambda x : int(x))
})).eval()
```