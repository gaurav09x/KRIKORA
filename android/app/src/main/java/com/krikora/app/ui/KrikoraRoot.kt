package com.krikora.app.ui

import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.DateRange
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Star
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavGraphBuilder
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.krikora.app.core.AppContainer
import com.krikora.app.feature.community.CommunityCreateScreen
import com.krikora.app.feature.community.CommunityCreateViewModel
import com.krikora.app.feature.community.CommunityDetailScreen
import com.krikora.app.feature.community.CommunityDetailViewModel
import com.krikora.app.feature.community.CommunityListScreen
import com.krikora.app.feature.community.CommunityListViewModel
import com.krikora.app.feature.competition.CompetitionDetailScreen
import com.krikora.app.feature.competition.CompetitionViewModel
import com.krikora.app.feature.coverage.CoverageScreen
import com.krikora.app.feature.coverage.CoverageViewModel
import com.krikora.app.feature.explore.ExploreScreen
import com.krikora.app.feature.explore.ExploreViewModel
import com.krikora.app.feature.home.HomeScreen
import com.krikora.app.feature.home.HomeViewModel
import com.krikora.app.feature.intelligence.IntelligenceScreen
import com.krikora.app.feature.intelligence.IntelligenceViewModel
import com.krikora.app.feature.live.LiveMatchDetailScreen
import com.krikora.app.feature.live.LiveMatchDetailViewModel
import com.krikora.app.feature.live.LiveScreen
import com.krikora.app.feature.live.LiveViewModel
import com.krikora.app.feature.matches.MatchDetailScreen
import com.krikora.app.feature.matches.MatchDetailViewModel
import com.krikora.app.feature.matches.MatchesScreen
import com.krikora.app.feature.matches.MatchesViewModel
import com.krikora.app.feature.player.PlayerDetailScreen
import com.krikora.app.feature.player.PlayerViewModel
import com.krikora.app.feature.profile.ProfileScreen
import com.krikora.app.feature.profile.ProfileViewModel
import com.krikora.app.feature.statistics.StatisticsScreen
import com.krikora.app.feature.statistics.StatisticsViewModel
import com.krikora.app.feature.team.TeamDetailScreen
import com.krikora.app.feature.team.TeamViewModel
import com.krikora.app.feature.expansion.ArchaeologyScreen
import com.krikora.app.feature.expansion.ArchaeologyViewModel
import com.krikora.app.feature.expansion.AtlasScreen
import com.krikora.app.feature.expansion.AtlasViewModel
import com.krikora.app.feature.expansion.CommunityBoardsScreen
import com.krikora.app.feature.expansion.CommunityBoardsViewModel
import com.krikora.app.feature.expansion.DailyScreen
import com.krikora.app.feature.expansion.DailyViewModel
import com.krikora.app.feature.expansion.DetectiveScreen
import com.krikora.app.feature.expansion.DetectiveViewModel
import com.krikora.app.feature.expansion.DiscoveriesScreen
import com.krikora.app.feature.expansion.DiscoveriesViewModel
import com.krikora.app.feature.expansion.DnaCompareViewModel
import com.krikora.app.feature.expansion.DreamXiScreen
import com.krikora.app.feature.expansion.DreamXiViewModel
import com.krikora.app.feature.expansion.GraphScreen
import com.krikora.app.feature.expansion.GraphViewModel
import com.krikora.app.feature.expansion.HubScreen
import com.krikora.app.feature.expansion.KnowledgeScreen
import com.krikora.app.feature.expansion.KnowledgeViewModel
import com.krikora.app.feature.expansion.PlayerDnaCompareScreen
import com.krikora.app.feature.expansion.PlayerDnaScreen
import com.krikora.app.feature.expansion.PlayerDnaViewModel
import com.krikora.app.feature.expansion.PredictionsScreen
import com.krikora.app.feature.expansion.PredictionsViewModel
import com.krikora.app.feature.expansion.RecordsExplorerScreen
import com.krikora.app.feature.expansion.RecordsExplorerViewModel
import com.krikora.app.feature.expansion.RivalryScreen
import com.krikora.app.feature.expansion.RivalryViewModel
import com.krikora.app.feature.expansion.SimulateScreen
import com.krikora.app.feature.expansion.SimulateViewModel
import com.krikora.app.feature.expansion.VenueUniverseScreen
import com.krikora.app.feature.expansion.VenueUniverseViewModel

private data class Tab(val route: String, val label: String, val icon: ImageVector)

private val tabs = listOf(
    Tab("home", "Home", Icons.Default.Home),
    Tab("matches", "Matches", Icons.Default.DateRange),
    Tab("explore", "Explore", Icons.Default.Search),
    Tab("statistics", "Statistics", Icons.Default.Star),
    Tab("profile", "Profile", Icons.Default.Person),
)

@Composable
fun KrikoraRoot(container: AppContainer) {
    val navController = rememberNavController()
    val backStackEntry by navController.currentBackStackEntryAsState()
    val currentRoute = backStackEntry?.destination?.route ?: "home"
    val showBottomBar = tabs.any { it.route == currentRoute }

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        bottomBar = {
            if (showBottomBar) {
                NavigationBar(
                    containerColor = MaterialTheme.colorScheme.surface,
                    tonalElevation = 0.dp,
                ) {
                    tabs.forEach { tab ->
                        val selected = currentRoute == tab.route
                        NavigationBarItem(
                            selected = selected,
                            onClick = {
                                if (currentRoute != tab.route) {
                                    navController.navigate(tab.route) {
                                        popUpTo("home") { saveState = true }
                                        launchSingleTop = true
                                        restoreState = true
                                    }
                                }
                            },
                            icon = { Icon(imageVector = tab.icon, contentDescription = tab.label) },
                            label = {
                                Text(
                                    text = tab.label,
                                    fontWeight = if (selected) FontWeight.Bold else FontWeight.Medium,
                                )
                            },
                            colors = NavigationBarItemDefaults.colors(
                                selectedIconColor = MaterialTheme.colorScheme.onSecondary,
                                selectedTextColor = MaterialTheme.colorScheme.secondary,
                                indicatorColor = MaterialTheme.colorScheme.secondary,
                                unselectedIconColor = MaterialTheme.colorScheme.onSurfaceVariant,
                                unselectedTextColor = MaterialTheme.colorScheme.onSurfaceVariant,
                            ),
                        )
                    }
                }
            }
        },
    ) { innerPadding ->
        NavHost(
            navController = navController,
            startDestination = "home",
            modifier = Modifier.padding(innerPadding),
        ) {
            composable("home") {
                val vm: HomeViewModel = viewModel(factory = container.viewModelFactory { HomeViewModel(container.repository) })
                HomeScreen(
                    viewModel = vm,
                    onOpenMatch = { id -> navController.navigate("match/$id") },
                    onOpenCoverage = { navController.navigate("coverage") },
                    onOpenCommunity = { navController.navigate("community") },
                    onOpenMatches = { navController.navigate("matches") },
                    onOpenIntelligence = { navController.navigate("intelligence") },
                    onOpenHub = { navController.navigate("hub") },
                    onOpenLive = { navController.navigate("live") },
                    onOpenLiveMatch = { match -> match.sourceId?.let { navController.navigate("live_match/$it") } ?: navController.navigate("live") },
                )
            }
            composable("live") {
                val vm: LiveViewModel = viewModel(factory = container.viewModelFactory { LiveViewModel(container.repository) })
                LiveScreen(viewModel = vm, onBack = { navController.popBackStack() }, onOpenMatch = { match -> match.sourceId?.let { navController.navigate("live_match/$it") } })
            }
            composable(
                route = "live_match/{sourceId}",
                arguments = listOf(navArgument("sourceId") { type = NavType.StringType }),
            ) { entry ->
                val sourceId = entry.arguments?.getString("sourceId") ?: ""
                val vm: LiveMatchDetailViewModel = viewModel(key = "live_match_$sourceId", factory = container.viewModelFactory { LiveMatchDetailViewModel(container.repository, sourceId) })
                LiveMatchDetailScreen(viewModel = vm, onBack = { navController.popBackStack() })
            }
            composable("matches") {
                val vm: MatchesViewModel = viewModel(factory = container.viewModelFactory { MatchesViewModel(container.repository) })
                MatchesScreen(viewModel = vm, onOpenMatch = { id -> navController.navigate("match/$id") })
            }
            composable("explore") {
                val vm: ExploreViewModel = viewModel(factory = container.viewModelFactory { ExploreViewModel(container.repository) })
                ExploreScreen(
                    viewModel = vm,
                    onOpenPlayer = { id -> navController.navigate("player/$id") },
                    onOpenTeam = { id -> navController.navigate("team/$id") },
                    onOpenCompetition = { id -> navController.navigate("competition/$id") },
                    onOpenMatch = { id -> navController.navigate("match/$id") },
                )
            }
            composable("statistics") {
                val vm: StatisticsViewModel = viewModel(factory = container.viewModelFactory { StatisticsViewModel(container.repository) })
                StatisticsScreen(
                    viewModel = vm,
                    onOpenPlayer = { id -> navController.navigate("player/$id") },
                    onOpenMatch = { id -> navController.navigate("match/$id") },
                )
            }
            composable("profile") {
                val vm: ProfileViewModel = viewModel(factory = container.viewModelFactory { ProfileViewModel(container.preferences, container.repository) })
                ProfileScreen(viewModel = vm, onBack = { navController.popBackStack() })
            }
            composable("coverage") {
                val vm: CoverageViewModel = viewModel(factory = container.viewModelFactory { CoverageViewModel(container.repository) })
                CoverageScreen(viewModel = vm, onBack = { navController.popBackStack() })
            }
            composable("community") {
                val vm: CommunityListViewModel = viewModel(factory = container.viewModelFactory { CommunityListViewModel(container.repository) })
                CommunityListScreen(
                    viewModel = vm,
                    onBack = { navController.popBackStack() },
                    onOpenMatch = { id -> navController.navigate("community/$id") },
                    onNewMatch = { navController.navigate("community/new") },
                )
            }
            composable("community/new") {
                val vm: CommunityCreateViewModel = viewModel(factory = container.viewModelFactory { CommunityCreateViewModel(container.repository, container.preferences) })
                CommunityCreateScreen(
                    viewModel = vm,
                    onBack = { navController.popBackStack() },
                    onCreated = { id ->
                        navController.navigate("community/$id") {
                            popUpTo("community/new") { inclusive = true }
                        }
                    },
                )
            }
            composable("intelligence") {
                val vm: IntelligenceViewModel = viewModel(factory = container.viewModelFactory { IntelligenceViewModel(container.repository) })
                IntelligenceScreen(
                    viewModel = vm,
                    onBack = { navController.popBackStack() },
                    onOpenPlayer = { id -> navController.navigate("player/$id") },
                )
            }
            detailRoute("match/{id}") { id ->
                val vm: MatchDetailViewModel = viewModel(key = "match_$id", factory = container.viewModelFactory { MatchDetailViewModel(container.repository, id) })
                MatchDetailScreen(viewModel = vm, onBack = { navController.popBackStack() }, onOpenPlayer = { playerId -> navController.navigate("player/$playerId") })
            }
            detailRoute("player/{id}") { id ->
                val vm: PlayerViewModel = viewModel(key = "player_$id", factory = container.viewModelFactory { PlayerViewModel(container.repository, container.preferences, id) })
                PlayerDetailScreen(viewModel = vm, onBack = { navController.popBackStack() }, onOpenDna = { playerId -> navController.navigate("dna/$playerId") })
            }
            detailRoute("team/{id}") { id ->
                val vm: TeamViewModel = viewModel(key = "team_$id", factory = container.viewModelFactory { TeamViewModel(container.repository, container.preferences, id) })
                TeamDetailScreen(viewModel = vm, onBack = { navController.popBackStack() }, onOpenMatch = { matchId -> navController.navigate("match/$matchId") }, onOpenPlayer = { playerId -> navController.navigate("player/$playerId") })
            }
            detailRoute("competition/{id}") { id ->
                val vm: CompetitionViewModel = viewModel(key = "competition_$id", factory = container.viewModelFactory { CompetitionViewModel(container.repository, id) })
                CompetitionDetailScreen(viewModel = vm, onBack = { navController.popBackStack() })
            }
            detailRoute("community/{id}") { id ->
                val vm: CommunityDetailViewModel = viewModel(key = "community_$id", factory = container.viewModelFactory { CommunityDetailViewModel(container.repository, container.preferences, id) })
                CommunityDetailScreen(viewModel = vm, onBack = { navController.popBackStack() })
            }
            // ------------------------------------------------- expansion features
            composable("hub") {
                HubScreen(
                    onBack = { navController.popBackStack() },
                    onOpen = { route -> navController.navigate(route) },
                    onOpenPlayer = { id -> navController.navigate("player/$id") },
                )
            }
            composable("dna_compare") {
                val vm: DnaCompareViewModel = viewModel(factory = container.viewModelFactory { DnaCompareViewModel(container.expansionRepository) })
                PlayerDnaCompareScreen(viewModel = vm, onBack = { navController.popBackStack() })
            }
            composable("simulate") {
                val vm: SimulateViewModel = viewModel(factory = container.viewModelFactory { SimulateViewModel(container.expansionRepository) })
                SimulateScreen(viewModel = vm, onBack = { navController.popBackStack() })
            }
            composable("detective") {
                val vm: DetectiveViewModel = viewModel(factory = container.viewModelFactory { DetectiveViewModel(container.expansionRepository) })
                DetectiveScreen(viewModel = vm, onBack = { navController.popBackStack() })
            }
            composable("rivalry") {
                val vm: RivalryViewModel = viewModel(factory = container.viewModelFactory { RivalryViewModel(container.expansionRepository) })
                RivalryScreen(viewModel = vm, onBack = { navController.popBackStack() }, onOpenMatch = { id -> navController.navigate("match/$id") })
            }
            composable("dreamxi") {
                val vm: DreamXiViewModel = viewModel(factory = container.viewModelFactory { DreamXiViewModel(container.expansionRepository) })
                DreamXiScreen(viewModel = vm, onBack = { navController.popBackStack() }, onOpenPlayer = { id -> navController.navigate("player/$id") })
            }
            composable("records") {
                val vm: RecordsExplorerViewModel = viewModel(factory = container.viewModelFactory { RecordsExplorerViewModel(container.expansionRepository) })
                RecordsExplorerScreen(
                    viewModel = vm,
                    onBack = { navController.popBackStack() },
                    onOpenPlayer = { id -> navController.navigate("player/$id") },
                    onOpenMatch = { id -> navController.navigate("match/$id") },
                )
            }
            composable("knowledge") {
                val vm: KnowledgeViewModel = viewModel(factory = container.viewModelFactory { KnowledgeViewModel(container.expansionRepository) })
                KnowledgeScreen(viewModel = vm, onBack = { navController.popBackStack() })
            }
            composable("community_boards") {
                val vm: CommunityBoardsViewModel = viewModel(factory = container.viewModelFactory { CommunityBoardsViewModel(container.expansionRepository) })
                CommunityBoardsScreen(viewModel = vm, onBack = { navController.popBackStack() })
            }
            composable("venues") {
                val vm: VenueUniverseViewModel = viewModel(factory = container.viewModelFactory { VenueUniverseViewModel(container.expansionRepository) })
                VenueUniverseScreen(viewModel = vm, onBack = { navController.popBackStack() }, onOpenPlayer = { id -> navController.navigate("player/$id") })
            }
            composable("archaeology") {
                val vm: ArchaeologyViewModel = viewModel(factory = container.viewModelFactory { ArchaeologyViewModel(container.expansionRepository, 0) })
                ArchaeologyScreen(viewModel = vm, onBack = { navController.popBackStack() })
            }
            composable("graph") {
                val vm: GraphViewModel = viewModel(factory = container.viewModelFactory { GraphViewModel(container.expansionRepository) })
                GraphScreen(
                    viewModel = vm,
                    onBack = { navController.popBackStack() },
                    onOpenPlayer = { id -> navController.navigate("player/$id") },
                    onOpenTeam = { id -> navController.navigate("team/$id") },
                    onOpenMatch = { id -> navController.navigate("match/$id") },
                )
            }
            composable("discoveries") {
                val vm: DiscoveriesViewModel = viewModel(factory = container.viewModelFactory { DiscoveriesViewModel(container.expansionRepository) })
                DiscoveriesScreen(
                    viewModel = vm,
                    onBack = { navController.popBackStack() },
                    onOpenPlayer = { id -> navController.navigate("player/$id") },
                    onOpenMatch = { id -> navController.navigate("match/$id") },
                )
            }
            composable("atlas") {
                val vm: AtlasViewModel = viewModel(factory = container.viewModelFactory { AtlasViewModel(container.expansionRepository) })
                AtlasScreen(
                    viewModel = vm,
                    onBack = { navController.popBackStack() },
                    onOpenTeam = { id -> navController.navigate("team/$id") },
                    onOpenPlayer = { id -> navController.navigate("player/$id") },
                )
            }
            composable("daily") {
                val vm: DailyViewModel = viewModel(factory = container.viewModelFactory { DailyViewModel(container.expansionRepository) })
                DailyScreen(
                    viewModel = vm,
                    onBack = { navController.popBackStack() },
                    onOpenMatch = { id -> navController.navigate("match/$id") },
                    onOpenPlayer = { id -> navController.navigate("player/$id") },
                )
            }
            composable("predictions") {
                val vm: PredictionsViewModel = viewModel(factory = container.viewModelFactory { PredictionsViewModel(container.expansionRepository) })
                PredictionsScreen(viewModel = vm, onBack = { navController.popBackStack() })
            }
            detailRoute("dna/{id}") { id ->
                val vm: PlayerDnaViewModel = viewModel(key = "dna_$id", factory = container.viewModelFactory { PlayerDnaViewModel(container.expansionRepository, id) })
                PlayerDnaScreen(viewModel = vm, onBack = { navController.popBackStack() })
            }
            detailRoute("innings/{id}") { id ->
                val vm: ArchaeologyViewModel = viewModel(key = "innings_$id", factory = container.viewModelFactory { ArchaeologyViewModel(container.expansionRepository, id) })
                ArchaeologyScreen(viewModel = vm, onBack = { navController.popBackStack() })
            }
        }
    }
}

private fun NavGraphBuilder.detailRoute(route: String, content: @Composable (Int) -> Unit) {
    composable(
        route = route,
        arguments = listOf(navArgument("id") { type = NavType.IntType }),
    ) { entry ->
        content(entry.arguments?.getInt("id") ?: 0)
    }
}
