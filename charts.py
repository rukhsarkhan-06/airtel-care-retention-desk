import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
def chart_city_bar(tickets):
    cities=['Bengaluru','Delhi','Hyderabad','Mumbai']; m=tickets.groupby('city').resolution_hours.mean().reindex(cities)
    fig,ax=plt.subplots(); m.plot.bar(ax=ax); ax.set_ylim(bottom=0); ax.set_title(f'{m.idxmax()} highest: {m.max():.2f} hours'); ax.set_ylabel('Hours'); fig.tight_layout();return fig
def chart_resolution_hist(tickets):
    fig,ax=plt.subplots(); x=tickets.resolution_hours.dropna(); ax.hist(x,bins=20);ax.set_title(f'Median resolution: {x.median():.1f} hours');return fig
def chart_corr_heatmap(features):
    fig,ax=plt.subplots(figsize=(10,8)); c=features.select_dtypes('number').corr();sns.heatmap(c,ax=ax,vmin=-1,vmax=1,cmap='coolwarm');ax.set_title(f'{len(c)} numeric variables: correlation');fig.tight_layout();return fig
