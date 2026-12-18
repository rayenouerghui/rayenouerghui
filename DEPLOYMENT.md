# Deployment Instructions for Animated GitHub Profile

## Step 1: Create Your GitHub Profile Repository

If you don't already have a repository named `rayenouerghui/rayenouerghui`:

1. Go to https://github.com/new
2. Repository name: `rayenouerghui` (must match your username exactly)
3. Make it **Public**
4. Initialize with a README
5. Click "Create repository"

## Step 2: Upload Files to Your Profile Repository

Copy these files from `/home/rayen/Desktop/mro_portfolio/github-profile/` to your `rayenouerghui/rayenouerghui` repository:

### Required Files:
- `ascii-portrait.svg` - Your animated ASCII portrait
- `info-card.svg` - Your neofetch-style info card
- `contrib-heatmap.svg` - Your animated contribution heatmap
- `data/` - Folder containing `profile_info.json` and `contributions.json`
- `scripts/` - Folder containing all Python scripts
- `.github/` - Folder containing GitHub Actions workflow

### Optional Files:
- `source-photo.png` - Your original photo (not needed for display)
- `source-prepped.png` - Prepped photo (not needed for display)

## Step 3: Update Your README.md

1. Go to your `rayenouerghui/rayenouerghui` repository on GitHub
2. Click on `README.md`
3. Click the pencil icon to edit
4. Replace the entire content with the snippet from `PROFILE_SNIPPET.md`:

```html
<div align="center">

<!-- Terminal Profile Header -->
<h3><code>rayenouerghui@github ~ $ whoami</code></h3>

<table>
  <tr>
    <td valign="top"><img src="./ascii-portrait.svg" width="370" alt="ASCII portrait" /></td>
    <td valign="top"><img src="./info-card.svg" width="490" alt="Info card" /></td>
  </tr>
</table>

<br>
<br>

<!-- Animated GitHub Contributions Heatmap -->
<h3><code>rayenouerghui@github ~ $ ./contributions.sh</code></h3>

<img src="./contrib-heatmap.svg" width="860" alt="GitHub contribution graph — auto-refreshed daily" />

<br>
<br>

</div>
```

5. Commit changes

## Step 4: Enable GitHub Actions (Optional but Recommended)

The included GitHub Action will automatically update your contribution heatmap daily.

1. Go to your repository on GitHub
2. Click on the **Actions** tab
3. If prompted, click "I understand my workflows, go ahead and enable them"
4. The workflow will run automatically on a schedule (daily at midnight UTC)

## Step 5: Verify Your Profile

Visit https://github.com/rayenouerghui to see your new animated terminal profile!

## Manual Updates (If Needed)

If you want to manually update your profile in the future:

### Update Contribution Heatmap:
```bash
cd /home/rayen/Desktop/mro_portfolio/github-profile
export GH_PROFILE_USER="rayenouerghui"
python3 scripts/fetch_contributions.py
python3 scripts/render_heatmap_svg.py
```

### Update Info Card:
```bash
# Edit data/profile_info.json with new information
python3 scripts/make_info_card.py
```

### Update ASCII Portrait:
```bash
# Replace source-photo.png with new photo
python3 scripts/make_ascii_svg.py
```

Then upload the updated SVG files to your GitHub repository.

## Customization

### Edit Profile Information:
Edit `data/profile_info.json` to change:
- Your role
- Focus areas
- Tech stack
- Highlights

### Change Photo:
Replace `source-photo.png` with a new photo and run:
```bash
python3 scripts/make_ascii_svg.py
```

## Troubleshooting

**Images not showing on GitHub:**
- Make sure all SVG files are in the root of your repository
- Check file paths in README.md (should be `./ascii-portrait.svg`, etc.)
- Ensure repository is public

**GitHub Actions not running:**
- Go to Actions tab and enable workflows
- Check the workflow file in `.github/workflows/`

**Want to regenerate everything:**
```bash
cd /home/rayen/Desktop/mro_portfolio/github-profile
export GH_PROFILE_USER="rayenouerghui"
python3 scripts/fetch_contributions.py
python3 scripts/render_heatmap_svg.py
python3 scripts/make_info_card.py
python3 scripts/make_ascii_svg.py
```
