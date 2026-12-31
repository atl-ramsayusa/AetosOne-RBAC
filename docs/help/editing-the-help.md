# Editing the help

[Help index](README.md)

The help is a set of Markdown files in this repository. There is no build step and no separate site: GitHub shows the files as pages. A change is live as soon as it is merged to `main`. It needs no release.

## Where the files are

| Path | What it is |
| --- | --- |
| `docs/help/README.md` | The index. GitHub shows it when you open the folder |
| `docs/help/*.md` | One file for each page |
| `docs/help/images/` | The screenshots |
| `README.md` | The front page. It links to the index |

The panel itself does not link to these pages.

## Change a page

In the browser:

1. Open the page on GitHub and press the pencil.
2. Edit the text. **Preview** shows how it will look.
3. Press **Commit changes**, choose a new branch, and open a pull request.
4. Merge it when the checks pass.

On your computer:

```bash
git switch -c help-my-change
# edit the files under docs/help/
git add docs/help
git commit -m "Explain how to ..."
git push -u origin help-my-change
```

Then open a pull request on GitHub. The checks test the code, not the text, so read the preview yourself.

## Add a page

1. Create `docs/help/my-topic.md`. Use lower case and hyphens.
2. Start from this:

   ```markdown
   # My topic

   [Help index](README.md)

   One sentence on what this is for.

   ## Do the thing

   1. Press **Button**.
   2. Press **Save**.

   > **What this changes:** Who is affected, when, and whether it can be undone.
   ```

3. Add a row to the right table in `docs/help/README.md`:

   ```markdown
   | [My topic](my-topic.md) | Do the thing |
   ```

4. Link to it from related pages.

## Link between pages

| To link to | Write |
| --- | --- |
| Another page | `[Users](users.md)` |
| A heading on another page | `[Clone](roles.md#clone-a-role)` |
| The front page | `[README](../../README.md)` |

A heading's link is its text in lower case, with hyphens for spaces and without punctuation. If you rename a heading, search for its old link: `grep -rn "#old-heading" docs README.md`.

## Add or replace a screenshot

Never use your own home. Screenshots are public, and yours show names, rooms and devices. Use a scratch AetosOne with demo devices.

### 1. Start a scratch AetosOne

You need Python 3.14. From the root of the repository:

```bash
python3.14 -m venv .venv
.venv/bin/pip install -r requirements-test.txt
.venv/bin/python testsupport/install_integration_requirements.py

mkdir -p /tmp/rbac-demo/custom_components
ln -s "$PWD/custom_components/aetosone_rbac" /tmp/rbac-demo/custom_components/
cat > /tmp/rbac-demo/configuration.yaml <<'EOF'
frontend:
config:
history:
logbook:
person:
demo:
EOF

.venv/bin/hass -c /tmp/rbac-demo
```

If the log says that a module such as `numpy` is missing, install it with `.venv/bin/pip install numpy` and start again. On Linux the demo cameras also need the system package `libturbojpeg`.

### 2. Fill it

1. Open `http://127.0.0.1:8123` and create the owner with a made-up name.
2. Add a few users with made-up names, and give the demo devices an area.
3. Add the integration under **Settings > Devices & services**, and accept the move. When `hass` stops to restart, run the last command again.
4. Open `http://127.0.0.1:8123/aetosone-rbac`, create roles, and give them to people.
5. For the Denials tab, sign in as one of them in a private window and try something the role refuses.

The tab under **Settings > People** needs the AetosOne frontend, so a scratch copy shows the page in the sidebar instead.

### 3. Take the picture

- Make the browser window about 1120 pixels wide, on a high-density screen or at a device pixel ratio of 2.
- Crop to the part you describe. Leave out the title bar and the sidebar, so a picture stays right when a name changes.
- For a whole tab, take one picture in light mode and one in dark mode. The theme is on your profile page.
- Save as PNG in `docs/help/images/`, named after what it shows, such as `guest-end-date.png`. The dark one has the same name with `-dark`. Aim for less than 200 KB.

### 4. Put it on the page

One picture:

```html
<img alt="What the picture shows, in words" src="images/my-picture.png" width="640">
```

A light and a dark one, where GitHub picks the one that fits the reader:

```html
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/my-tab-dark.png">
  <img alt="What the picture shows, in words" src="images/my-tab.png">
</picture>
```

Always fill in `alt`. It is what a screen reader says. To replace a picture, save the new one under the same name.

When you are done, stop `hass` and delete `/tmp/rbac-demo`.

## When the panel changes

Update the help in the same pull request as the change.

| If you change | Check |
| --- | --- |
| A button or label in `frontend/aetosone-rbac-panel.js` | The page of that tab, and its screenshots |
| A starting point in `starters.py` | The table in `roles.md` |
| A built-in role in `policy.py` | The table in `roles.md` |
| A denial reason in the panel | The table in `denials.md` |

To find every place that names a button: `grep -rn "Save changes" docs/help`.

## Writing style

- Write to "you", in short sentences.
- Put the names of buttons and tabs in **bold**, exactly as on the screen.
- One action for each step.
- Give each action a **What this changes** note.
- Describe only what the released version does.
