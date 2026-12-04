---
title: "Puzzle: Loop the Loop aka Fences"
date: "2009-12-06 12:08:00 -0600"
tags: ["loop the loop", "logic", "puzzle"]
media_subpath: "/assets/img/posts/puzzle-loop-loop-aka-fences"
blogger_url: "https://retirementexperiment.blogspot.com/2009/12/puzzle-loop-loop-aka-fences.html"
---

![](curr.jpg){: .left w="200" h="146" }**S**everal weeks ago, I started to doodle on the newspaper (*The Times of India*) whenever I saw the “Loop The Loop” puzzle. I liked it enough to research it a bit more.

It is really a logic puzzle, and can vary in difficulty from very easy to very difficult. The **rules** are simple: You are given a grid of squares, with several cells having a number in them. You have to draw lines such that they form one loop. The number in each cell indicates the number of edges that the loop touches in that cell. There should only be one overall loop.

I found an online version here in <http://www.puzzle-loop.com/>. (You can choose the degree of difficulty from the left panel). Try it out.

For those of you who want the game to your PC (to play even when you are not connected to the Web) you can download) [Loopy](http://download.cnet.com/Loopy-Puzzle/3000-18536_4-10608496.html).

If you have tried it a few times, like the puzzles and are mathematically or logically inclined, then read on.

**Preprocessing:** Also, there is lots of preprocessing that is possible. It is pure pattern recognition. Two 3’s together mean something. A 0 next to a 3 is a fairly big hint. Also, by dividing the squares into corner squares, edge squares and interior squares, you can gain some additional insights to help you solve the problem.

**Integer Program:** This whole problem lends itself very nicely to be modeled as an integer program, with each edge being a 0/1 binary variable. It is a very good IP modeling exercise in itself. Since multiple loops are not allowed, the sub-tour elimination constraints make the model a little unwieldy.)

**Composing:** To compose one of these problems can be a fun challenge. (Think of it as the dual to solving the puzzle.) The fact that there is only one solution makes it a very challenging puzzle to compose: For a given loop, how to go about revealing only the least number of numbers in cells?

Related Post:  
[Flood-It]({{ '/2009/03/flood-it-game.html' | relative_url }})
