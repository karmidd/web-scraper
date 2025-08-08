# Distributed Web Scraper

A multi-worker web scraping system that distributes workload across multiple devices with different IP addresses to efficiently scrape large lists of URLs while avoiding rate limits and IP blocks.

## 🎯 Overview

This project enables you to run web scraping tasks across multiple workers (VPSs, different computers, cloud instances, etc.) that coordinate through a centralized web server. Each worker processes batches of URLs and automatically passes turns to the next worker, creating an efficient distributed scraping pipeline.

### Key Features

- **Multi-Worker Coordination**: Distribute scraping across unlimited workers with different IP addresses
- **Automatic Turn Management**: Workers automatically pass turns when batches are complete
- **Real-Time Dashboard**: Web interface showing progress, current worker, and activity logs
- **Manual Override Controls**: Buttons to manually change progress or pass turns
- **Rate Limit Handling**: Automatic detection and graceful handling of rate limits
- **Progress Persistence**: Global progress tracking ensures no URLs are missed or duplicated
- **Fault Tolerance**: Workers can join/leave without disrupting the overall process

## 🏗️ Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│    Worker 1     │    │    Worker 2     │    │    Worker N     │
│   (Device A)    │    │   (Device B)    │    │   (Device C)    │
│                 │    │                 │    │                 │
│  scraper.py     │    │  scraper.py     │    │  scraper.py     │
│  urls.txt       │    │  urls.txt       │    │  urls.txt       │
│  results.csv    │    │  results.csv    │    │  results.csv    │
└─────────┬───────┘    └─────────┬───────┘    └─────────┬───────┘
          │                      │                      │
          └──────────────────────┼──────────────────────┘
                                 │
                    ┌─────────────▼─────────────┐
                    │   Coordination Server    │
                    │     (ngrok/hosted)       │
                    │                          │
                    │  • Turn Management       │
                    │  • Progress Tracking     │
                    │  • Web Dashboard         │
                    │  • Activity Logging      │
                    └──────────────────────────┘
```

## 📋 Requirements

### For Each Worker:
- Python 3.7+
- Required Python packages:
  ```bash
  pip install cloudscraper beautifulsoup4 requests
  ```

### For Coordination Server:
- Node.js and npm
- Express.js server (provided)
- Online hosting service (ngrok recommended)

## 🚀 Quick Start

### Step 1: Set Up the Coordination Server

1. **Install ngrok** (recommended) or any online hosting service:
   ```bash
   # Download ngrok from https://ngrok.com/
   # Or use: npm install -g ngrok
   ```

2. **Start the coordination server**:
   ```bash
   node server.js
   ```

3. **Expose server online** (using ngrok):
   ```bash
   ngrok http 3000
   ```
   if the above doesn't work, try:
   ```bash
   npx ngrok http 3000
   ```
   Copy the generated URL (e.g., `https://abc123.ngrok.io`)

### Step 2: Prepare Your Workers

1. **Customize the scraper** (`scraper.py`):
   - Update CSV headers in `initialize_csv()` method
   - Modify extractor methods (`extract_name()`, `extract_img()`, etc.)
   - Adjust batch size and timing as needed

2. **Create your URL list**:
   - Create a text file with one URL per line
   - **IMPORTANT**: This file must be identical on all workers

3. **Deploy to each worker device**:
   - Copy the **exact same** `scraper.py` file
   - Copy the **exact same** URL text file
   - Ensure Python and required packages are installed

### Step 3: Run the Workers

On each worker device, run:
```bash
python scraper.py <worker_id> <ngrok_url>
```

**Examples:**
```bash
# Worker 1
python scraper.py 1 https://abc123.ngrok.io

# Worker 2
python scraper.py 2 https://abc123.ngrok.io

# Worker 3
python scraper.py 3 https://abc123.ngrok.io
```

**Important Notes:**
- Worker IDs should be unique numbers (1, 2, 3, etc.)
- All workers must use the same ngrok URL
- Workers can be started in any order

### Step 4: Monitor Progress

Visit your dashboard at: `https://your-ngrok-url.ngrok.io/dashboard`

The dashboard shows:
- Current active worker
- Global progress (URLs processed)
- Worker status (active/waiting)
- Recent activity log
- Manual control buttons

## ⚙️ Configuration

### Scraper Configuration

In `scraper.py`, customize these settings:

```python
# Batch size (URLs per worker turn)
batch_size = 29  # Adjust based on target site's rate limits

# Total workers
total_workers = 4  # Change to match your worker count

# Wait times
wait_time = random.uniform(2, 5)  # Between requests
turn_wait = random.uniform(30, 60)  # Between turns
```

### CSV Output Configuration

Update the CSV headers and extractor methods:

```python
def initialize_csv(self):
    headers = [
        'Name',        # Update these to match your data
        'Image',       # Add/remove fields as needed
        'Price',       # Example additional field
        'Description'  # Example additional field
    ]

def extract_name(self, soup):
    # Customize extraction logic
    name_div = soup.find('div', class_='your-target-class')
    # ... your extraction logic
```

## 📊 Dashboard Features

### Real-Time Monitoring
- **Current Status**: Shows which worker is active
- **Progress Tracking**: Displays URLs processed out of total
- **Worker States**: Visual indicators for all workers
- **Activity Log**: Recent actions with timestamps

### Manual Controls
- **Change Progress**: Set progress to specific URL index
- **Pass Turn**: Manually pass turn to next worker
- **Reset State**: Reset entire coordination state
- **Refresh**: Update dashboard view

### API Endpoints
- `GET /state` - Get current global state
- `GET /my-turn/:worker_id` - Check if it's worker's turn
- `POST /pass-turn` - Pass turn to next worker
- `POST /update-progress` - Update progress without passing turn
- `POST /reset` - Reset coordination state

## 🔧 Troubleshooting

### Common Issues

**Workers not connecting to server:**
- Verify ngrok URL is correct and accessible

**Duplicate processing:**
- Ensure all workers have identical URL files
- Check that global progress is updating correctly
- Verify workers are properly passing turns

**Rate limiting:**
- Increase delays between requests
- Reduce batch sizes
- Add more random timing variation

**Workers getting stuck:**
- Use manual override buttons in dashboard
- Check worker logs for error messages
- Restart problematic workers

### Debug Mode

Enable debug mode in `scraper.py` by uncommenting:
```python
# Uncomment this line in scrape_single_website method:
self.debug_html_structure(soup, url)
```

This saves HTML samples for inspection when extractors aren't working properly.

## 📈 Best Practices

### Timing and Rate Limits
- Start with conservative timing (5-10 second delays)
- Gradually decrease delays if no rate limiting occurs
- Monitor target site's response times
- Use different user agents across workers

### Worker Management
- Start with 2-3 workers initially
- Add more workers gradually
- Monitor for diminishing returns
- Consider time zone differences for global workers

### Data Quality
- Implement data validation in extractors
- Handle missing data gracefully
- Log extraction failures for review
- Regularly check output CSV files

### Security and Ethics
- Respect robots.txt files
- Don't overload target servers
- Use appropriate delays between requests
- Consider reaching out to site owners for permission

## 📝 License

This project is provided as-is for educational and legitimate research purposes. Users are responsible for ensuring compliance with target websites' terms of service and applicable laws.

## 📞 Support

For issues or questions:
1. Check the troubleshooting section above
2. Review worker logs for error messages
3. Monitor the dashboard activity log
4. Test with a single worker first to isolate issues
