# Daily Physical AI

**Website:** https://kaarima.github.io/daily-physical-ai/

My illustrated diary: one small thing I learn every day on the way to building robots that work in the real world.

Topics: LeetCode in C++ · robotics · deep learning · physical AI · embedded · agents · papers · university courses (IIA4, INSAT)

<!-- diary:start -->
<!-- diary:end -->

<details>
<summary>How it works</summary>

```
python -m pip install -r requirements.txt
python diary.py new robotics "Why my robot arm overshoots"
python diary.py new university "SMV" "Kalman criterion"
python diary.py preview
python diary.py save
```

To make it your own, edit `config.json` (title, name, topics).

Each entry is a folder with short notes and one or two pictures. The script turns them into a page, adds it to this README and the website, and builds a PDF booklet for each finished month.

</details>
