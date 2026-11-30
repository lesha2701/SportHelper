import SportArenaKit
import SwiftUI

/// The catalogue of trainers' offers (the «Тренеры» tab).
struct CoachesView: View {
    @Environment(AuthStore.self) private var auth
    @Bindable var store: CoachesStore
    @State private var query = ""
    @State private var sports = CommonSports.all
    @State private var mode = Mode.catalogue
    /// Shown inside another navigation stack (a coach reaches the catalogue from the profile) instead of being a tab of its own.
    var embedded = false

    /// The two halves of the tab: the trainers' offers, and the form for someone who did not find who they need.
    private enum Mode: String, CaseIterable, Identifiable {
        case catalogue = "Каталог"
        case match = "Подобрать тренера"

        var id: String { rawValue }
    }

    var body: some View {
        if embedded { screen } else { NavigationStack { screen } }
    }

    private var screen: some View {
        VStack(spacing: 0) {
            Picker("Раздел", selection: $mode) {
                ForEach(Mode.allCases) { Text($0.rawValue).tag($0) }
            }
            .pickerStyle(.segmented).padding(.horizontal, 16).padding(.vertical, 8)
            .accessibilityIdentifier("coaches.mode")
            switch mode {
            case .catalogue: catalogue
            case .match: MatchRequestView()
            }
        }
        .sagMainBar("Тренеры")
        .navigationDestination(for: CoachListingCard.self) { ListingDetailView(card: $0, store: store) }
    }

    private var catalogue: some View {
        content
            .searchable(text: $query, prompt: "Имя тренера или объявление")
            .toolbar { ToolbarItem(placement: .topBarTrailing) { filterMenu } }
            .task(id: store.filter) { await store.reload() }
            .task {
                if auth.profile.profile == nil { await auth.profile.refresh() }
                if let enabled = try? await auth.profile.registrationSports() { sports = enabled }
            }
            .onChange(of: profileSport, initial: true) { _, sport in
                store.applyProfileSport(sport)
            }
    }

    private var profileSport: String? {
        let profile = auth.profile.profile
        let coachMode = profile?.activeMode.map { $0 == "coach" } ?? (auth.user?.isCoach == true)
        return coachMode ? profile?.coach?.sport : profile?.player?.sport
    }

    @ViewBuilder private var content: some View {
        switch store.load {
        case .loading:
            ProgressView("Загрузка…").frame(maxHeight: .infinity)
        case .failed(let message):
            ContentUnavailableView {
                Label("Не удалось загрузить тренеров", systemImage: "exclamationmark.triangle")
            } description: {
                Text(message)
            } actions: {
                Button("Повторить") { Task { await store.reload() } }
            }
        case .loaded(let all):
            let shown = visible(all)
            if shown.isEmpty {
                ContentUnavailableView(
                    all.isEmpty ? "Пока нет объявлений" : "Ничего не найдено",
                    systemImage: "person.2",
                    description: Text(store.filter.isEmpty && query.isEmpty
                         ? "Когда тренеры опубликуют объявления, они появятся здесь." : "Попробуйте изменить поиск или фильтры.")
                )
            } else {
                List(shown) { listing in
                    NavigationLink(value: listing) { ListingCardView(listing: listing, isOwn: listing.coachUserId == auth.user?.id) }
                        .listRowInsets(EdgeInsets(top: 8, leading: 16, bottom: 8, trailing: 16))
                        .accessibilityIdentifier("coaches.listing")
                }
                .listStyle(.plain)
                .refreshable { await store.reload() }
                .accessibilityIdentifier("coaches.list")
            }
        }
    }

    /// The text search. A coach sees their own offers too, marked as theirs (the detail screen has no «Записаться» for them).
    private func visible(_ all: [CoachListingCard]) -> [CoachListingCard] {
        let text = query.trimmed.lowercased()
        return all.filter { listing in
            text.isEmpty || listing.title.lowercased().contains(text) || listing.coachFullName.lowercased().contains(text)
        }
    }

    private var filterMenu: some View {
        Menu {
            Picker("Вид спорта", selection: Binding(get: { store.filter.sport }, set: { store.selectSport($0) })) {
                Text("Любой спорт").tag(String?.none)
                ForEach(sports + (store.filter.sport.map { sports.contains($0) ? [] : [$0] } ?? []), id: \.self) {
                    Text($0).tag(String?.some($0))
                }
            }
            Picker("Формат", selection: $store.filter.format) {
                Text("Любой формат").tag(BookingFormat?.none)
                ForEach(BookingFormat.allCases) { Text($0.title).tag(BookingFormat?.some($0)) }
            }
            if !store.filter.isEmpty { Button("Сбросить фильтры", role: .destructive) {
                store.filter = CoachFilter()
                store.selectSport(nil)
            } }
        } label: {
            Image(systemName: store.filter.isEmpty ? "line.3.horizontal.decrease.circle" : "line.3.horizontal.decrease.circle.fill")
        }
        .accessibilityLabel("Фильтры")
        .accessibilityIdentifier("coaches.filter")
    }
}

extension CoachListingCard: Hashable {
    public func hash(into hasher: inout Hasher) { hasher.combine(id) }
}

struct ListingCardView: View {
    let listing: CoachListingCard
    var isOwn = false

    var body: some View {
        HStack(alignment: .top, spacing: 12) {
            RemoteImageView(fileId: listing.photoFileId)
                .frame(width: 84, height: 84)
                .clipShape(RoundedRectangle(cornerRadius: 12))
            VStack(alignment: .leading, spacing: 4) {
                if isOwn {
                    Text("Ваше объявление").font(.caption.bold()).textCase(.uppercase).foregroundStyle(Theme.primary)
                }
                Text(listing.title).font(.headline).lineLimit(2)
                CoachNameLabel(name: listing.coachFullName, isPro: listing.isProCoach).font(.subheadline).foregroundStyle(.secondary)
                Text([listing.sport, listing.specialization].compactMap { $0 }.joined(separator: " · ")).font(.footnote).foregroundStyle(.secondary)
                HStack(spacing: 8) {
                    if let price = listing.priceText { Text(price).font(.subheadline.weight(.semibold)).foregroundStyle(Theme.primary) }
                    if let rating = listing.ratingText { Label(rating, systemImage: "star.fill").font(.footnote).foregroundStyle(.orange) }
                    Text(listing.formats.map(\.title).joined(separator: ", ")).font(.footnote).foregroundStyle(.secondary)
                }
            }
        }
    }
}
