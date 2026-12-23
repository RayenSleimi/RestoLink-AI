# RestoLink AI

**Where should a restaurant manager intervene first when sales rise but service slows down?**

In October 2026, our three simulated restaurants recorded 945 more late orders than in September. **893 of those additional delays came from Ariana Jardin.** We built RestoLink to trace the change from the network dashboard down to a single restaurant, check what customers reported and compare two ways of forecasting the following week’s sales.

[Read the report in French](docs/Rapport_RestoLink.pdf) · [Explore the 24-month dashboard](docs/history.png) · [See the local assistant](docs/assistant.png)

![Power BI overview of sales, satisfaction, inventory and service in October 2026](docs/direction.png)

## What the data tells us

We used **simulated data** for Tunis Centre, Ariana Jardin and Sousse Corniche, covering November 2024 through October 2026. Power Query flags 1,905 of the 95,210 raw order records. Of the 93,305 valid orders, 88,955 were completed, generating 2,729,171.41 DT in sales before tax.

At Ariana Jardin, only 116 of 290 respondents gave four or five stars in October. That puts satisfaction at **40%**. Just 24.77% of the 1,171 people invited responded. We would start by comparing preparation and waiting times across shifts at Ariana Jardin, then check whether service improves in the following month. Survey responses alone cannot establish what caused the delays.

## Did machine learning improve the forecast?

![Sales forecast, observed sales and estimated delay risk by site and channel](docs/forecast.png)

We compared an Extra Trees regressor with a weekly baseline that repeats sales from the same weekday one week earlier. We measured mean absolute error in dinars per restaurant per day. Lower values are better.

| Method | Validation MAE | Test MAE, 6 Sep to 31 Oct 2026 |
| --- | ---: | ---: |
| Same weekday last week | 156.37 | **123.87** |
| Extra Trees | **130.61** | 125.51 |

Extra Trees won on validation. On the later test period the weekly baseline did better by 1.64 DT. We would keep that baseline as a benchmark for staffing and purchasing decisions. The dashboard shows the model’s estimate of **29,447.90 DT** for 1–7 November 2026. The estimate is a simulation. The test WAPE of 9.16% applies to the earlier period.

[Forecasting code](Code/previsions.py) · [Evaluation results](Donnees/Resultats/metriques.json) · [Power Query](Code/Requetes.pq) · [DAX measures](Code/Mesures.dax)

## Run the project on Windows

Download the repository with **Code → Download ZIP** and extract it to a short path. Open Command Prompt in the folder containing this README. Use 64-bit Python 3.11, 3.12 or 3.13.

### Power BI Desktop

Run `python PowerBI\prepare.py`. The script unpacks the nine-page Power BI project into `PowerBI\local`, points the model at your local data and opens it. Select **Home → Refresh**. If prompted, enable Power BI project support. To save a single file, use **File → Save as → Power BI file (*.pbix)**. Keep local copies on your computer.

### Streamlit and Qwen

Run `Code\Lancer.cmd`. The first launch installs the dependencies in a virtual environment, computes the indicators and starts the app at [localhost:8501](http://localhost:8501). Leave the terminal open. For local language support, start Ollama and install the model with `ollama pull qwen3.5:9b`. Python computes the indicators. Qwen interprets the question and can suggest an action for review.

Try asking **« Quel est le taux de satisfaction des clients à Ariana Jardin en octobre 2026 ? »** The result should match the 40% figure above. The app has its own filters, independent of Power BI.

![Local assistant showing the survey denominator and participation rate](docs/assistant.png)

### Reproduce the checks

After the first launch, use a second CMD window in the repository root. The forecast script regenerates the result files. The last command is optional and requires R.

```bat
call "%LOCALAPPDATA%\RestoLinkAI\env24\Scripts\activate.bat"
python Code\analyse.py --simulation
python Code\analyse.py
python Code\previsions.py
Rscript Code\verification.R
```
Use Ctrl + Click on the sidebar icons to navigate between dashboards in Power BI Desktop


## Authors

Developed jointly by [Rayen Sleimi](https://github.com/RayenSleimi) and [Ayoub Ben Khali](https://github.com/ayoub-benkhali).

RestoLink AI started as an academic Business Intelligence project at ESEN Manouba and evolved into a personal project combining data engineering, business intelligence, machine learning and generative AI.

Together, we worked on:

- Data preparation, transformation and quality control
- Dimensional modeling and DAX measures
- Interactive Power BI dashboards and UI/UX design
- Sales forecasting and delay risk prediction
- Statistical validation using Python and R
- Local AI assistant integration with Ollama, Qwen and Streamlit
- Testing, documentation and integration of the complete solution
