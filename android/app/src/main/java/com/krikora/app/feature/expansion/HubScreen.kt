package com.krikora.app.feature.expansion

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.krikora.app.ui.components.KrikoraCard
import com.krikora.app.ui.components.ScreenHeader
import com.krikora.app.ui.components.SectionTitle

private data class HubItem(val route: String, val title: String, val body: String, val tag: String)

private val hubItems = listOf(
    HubItem("dna_compare", "Player DNA", "Style axes, situation splits, consistency, phase rates, venue and opponent splits, style matchups.", "PROFILE"),
    HubItem("simulate", "What-If Simulator", "Chase probability, innings projection, tournament odds and era comparison. All labelled HYPOTHETICAL.", "SIMULATION"),
    HubItem("detective", "Cricket Detective", "Pick a fixed investigation, give the inputs, and read the verified answer with its limits.", "INVESTIGATION"),
    HubItem("rivalry", "Rivalry Universe", "Head-to-head records between teams and player-versus-player matchups.", "HEAD TO HEAD"),
    HubItem("dreamxi", "Dream XI Builder", "Build a team, see balance gaps and strengths, and compare two teams. User content.", "USER CONTENT"),
    HubItem("records", "Records Explorer", "Record progression over time, rarity, longest-standing records and milestone watch.", "RECORDS"),
    HubItem("knowledge", "Cricket Knowledge", "Rules explained, field placement map, bowling and batting education, and a quiz bank.", "LEARN"),
    HubItem("community_boards", "Community Leaderboards", "Batting, bowling and team leaders from community-scored matches only. Unverified.", "COMMUNITY"),
    HubItem("venues", "Stadium Universe", "Search venues, read scoring and team records, and compare grounds.", "VENUES"),
    HubItem("archaeology", "Ball-by-Ball Archaeology", "Delivery explorer and turning-point candidates for one innings.", "BALL BY BALL"),
    HubItem("graph", "Connections Graph", "Search an entity and see the teams, competitions, venues and players linked to it.", "GRAPH"),
    HubItem("discoveries", "Anomaly Hunter", "Statistical outliers with their method, baseline and sample size.", "DISCOVERIES"),
    HubItem("atlas", "Global Atlas", "Countries with stored matches, teams, venues, competitions and a player sample.", "ATLAS"),
    HubItem("daily", "Daily Discovery", "Today in cricket, the daily challenge, favourites and your personal feed.", "DAILY"),
    HubItem("predictions", "Prediction Arena", "Community prediction rules and leaderboard. Status is shown honestly.", "PREDICTIONS"),
)

@Composable
fun HubScreen(onBack: () -> Unit, onOpen: (String) -> Unit, onOpenPlayer: (Int) -> Unit) {
    LazyColumn(modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
        item {
            ScreenHeader(
                title = "Cricket Universe",
                subtitle = "15 tools built on stored KRIKORA data",
                onBack = onBack,
            )
        }
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                InfoNote("Every tool states where its numbers come from. Official records, user content and hypothetical simulations are kept apart and labelled.")
            }
        }
        item {
            Column(modifier = Modifier.padding(horizontal = 16.dp)) {
                SectionTitle("Explore")
                hubItems.forEach { item ->
                    KrikoraCard(
                        modifier = Modifier.padding(vertical = 5.dp),
                        onClick = { onOpen(item.route) },
                        padding = PaddingValues(14.dp),
                    ) {
                        TagLine(item.tag)
                        Spacer(Modifier.height(6.dp))
                        Text(
                            text = item.title,
                            style = MaterialTheme.typography.titleMedium,
                            color = MaterialTheme.colorScheme.onSurface,
                            fontWeight = FontWeight.Bold,
                        )
                        Spacer(Modifier.height(3.dp))
                        Text(
                            text = item.body,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            }
        }
    }
}
