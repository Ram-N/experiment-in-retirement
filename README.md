# An Experiment in Retirement

Archive of the Blogger blog *An Experiment in Retirement* (2008–2011), rebuilt as a Jekyll site with the [Chirpy](https://github.com/cotes2020/jekyll-theme-chirpy) theme and published at <https://ram-n.github.io/experiment-in-retirement/>.

Posts keep their original Blogspot paths (`/YYYY/MM/slug.html`). Comments were not migrated.

## Import

Posts were generated from a Google Takeout export with `tools/blogger_import.py`:

```sh
uv run --script tools/blogger_import.py path/to/feed.atom .
```

It reads the blog host and time zone from the `settings.csv` next to the feed, writes published posts to `_posts/`, drafts to `_drafts/`, and downloads Blogger-hosted images at original size to `assets/img/posts/<slug>/`.

## Local preview

```sh
bundle install
bundle exec jekyll serve          # add --drafts to include drafts
```
