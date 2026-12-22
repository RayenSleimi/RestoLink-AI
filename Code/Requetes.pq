// Requêtes du modèle à consulter séparément. Ajuster pDossier au dossier Donnees extrait.
// pDossier
"C:\BI\RestoLink-AI\Donnees" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]

// commandes_valides
let
    Source = commandes_brutes,
    #"Filtered Rows" = Table.SelectRows(Source, each ([restaurant_id] <> null and [restaurant_id] <> "")),
    #"Filtered Rows1" = Table.SelectRows(#"Filtered Rows", each [ca_ht] >= 0),
    #"Filtered Rows2" = Table.SelectRows(#"Filtered Rows1", each [sync_min] >= 0),
    Tri_source = Table.Sort(#"Filtered Rows2",{{"ligne_source", Order.Ascending}}),
    #"Removed Duplicates" = Table.Distinct(Table.Buffer(Tri_source), {"commande_id"})
in
    #"Removed Duplicates"

// correspondance_clients
let
    Source = Csv.Document(File.Contents(pDossier & "\Sources\correspondance_clients.csv"),[Delimiter=";", Columns=2, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    #"Changed Type" = Table.TransformColumnTypes(Source,{{"Column1", type text}, {"Column2", type text}}),
    #"Promoted Headers" = Table.PromoteHeaders(#"Changed Type", [PromoteAllScalars=true]),
    #"Changed Type1" = Table.TransformColumnTypes(#"Promoted Headers",{{"commande_id", type text}, {"client_id", type text}})
in
    #"Changed Type1"

// commandes_brutes
let
    Source = Csv.Document(File.Contents(pDossier & "\Sources\commandes_brutes.csv"),[Delimiter=";", Columns=10, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    #"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    #"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers",{{"commande_id", type text}, {"date", type date}, {"restaurant_id", type text}, {"canal", type text}, {"statut", type text}, {"ca_ht", type number}, {"cout_matiere", type number}, {"delai_min", type number}, {"promesse_min", Int64.Type}, {"sync_min", type number}}),
    #"Added Index" = Table.AddIndexColumn(#"Changed Type", "Index", 1, 1, Int64.Type),
    #"Renamed Columns" = Table.RenameColumns(#"Added Index",{{"Index", "ligne_source"}})
in
    #"Renamed Columns"

// rejets_qualite
let
    Source = Table.NestedJoin(commandes_brutes, {"ligne_source"}, commandes_valides, {"ligne_source"}, "commandes_valides", JoinKind.LeftAnti),
    #"Removed Columns" = Table.RemoveColumns(Source,{"commandes_valides"}),
    #"Added Custom" = Table.AddColumn(#"Removed Columns", "motif", each if [restaurant_id] = null or [restaurant_id] = "" then "Restaurant manquant"
else if [ca_ht] = null then "CA manquant"
else if [ca_ht] < 0 then "CA negatif"
else if [sync_min] < 0 then "Synchronisation negative"
else "Doublon exact")
in
    #"Added Custom"

// bilan_rejets
let
    Source = rejets_qualite,
    #"Grouped Rows" = Table.Group(Source, {"motif"}, {{"lignes", each Table.RowCount(_), Int64.Type}})
in
    #"Grouped Rows"

// Bilan_Qualite
let
    Bilan = #table(
        {"Controle", "Lignes"},
        {
            {"Commandes brutes", Table.RowCount(commandes_brutes)},
            {"Commandes valides", Table.RowCount(commandes_valides)},
            {"Lignes rejetees", Table.RowCount(rejets_qualite)}
        }
    )
in
    Table.TransformColumnTypes(Bilan,{{"Controle", type text},{"Lignes", Int64.Type}})

// commandes
let
    Source = commandes_valides,
    #"Merged Queries" = Table.NestedJoin(Source, {"commande_id"}, correspondance_clients, {"commande_id"}, "correspondance_clients", JoinKind.LeftOuter),
    #"Expanded correspondance_clients" = Table.ExpandTableColumn(#"Merged Queries", "correspondance_clients", {"client_id"}, {"client_id"}),
    #"Removed Columns" = Table.RemoveColumns(#"Expanded correspondance_clients",{"ligne_source"})
in
    #"Removed Columns"

// restaurants
let
    Source = Csv.Document(File.Contents(pDossier & "\Sources\restaurants.csv"),[Delimiter=";", Columns=3, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    #"Changed Type" = Table.TransformColumnTypes(Source,{{"Column1", type text}, {"Column2", type text}, {"Column3", type text}}),
    #"Promoted Headers" = Table.PromoteHeaders(#"Changed Type", [PromoteAllScalars=true]),
    #"Changed Type1" = Table.TransformColumnTypes(#"Promoted Headers",{{"restaurant_id", type text}, {"restaurant", type text}, {"ville", type text}})
in
    #"Changed Type1"

// calendrier
let
    Source = Csv.Document(File.Contents(pDossier & "\Sources\calendrier.csv"), [Delimiter=";", Columns=2, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    Entetes = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Jour = Table.TransformColumnTypes(Entetes, {{"date", type date}}, "en-US"),
    Mois = Table.TransformColumns(Jour, {{"mois", each Date.FromText(_ & "-01", [Format="yyyy-MM-dd",Culture="en-US"]), type date}}),
    Annee = Table.AddColumn(Mois,"Annee",each Date.Year([date]),Int64.Type)
in
    Annee

// stocks_jour
let
    Source = Csv.Document(File.Contents(pDossier & "\Sources\stocks_jour.csv"),[Delimiter=";", Columns=9, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    #"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    #"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers",{{"date", type date}, {"restaurant_id", type text}, {"stock_ouverture", type number}, {"achats", type number}, {"consommation", type number}, {"pertes", type number}, {"stock_cloture", type number}, {"minutes_ouverture", Int64.Type}, {"minutes_indispo", Int64.Type}})
in
    #"Changed Type"

// fournisseurs
let
    Source = Csv.Document(File.Contents(pDossier & "\Sources\fournisseurs.csv"),[Delimiter=";", Columns=3, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    #"Changed Type" = Table.TransformColumnTypes(Source,{{"Column1", type text}, {"Column2", type text}, {"Column3", type text}}),
    #"Promoted Headers" = Table.PromoteHeaders(#"Changed Type", [PromoteAllScalars=true]),
    #"Changed Type1" = Table.TransformColumnTypes(#"Promoted Headers",{{"fournisseur_id", type text}, {"fournisseur", type text}, {"famille", type text}})
in
    #"Changed Type1"

// approvisionnements
let
    Source = Csv.Document(File.Contents(pDossier & "\Sources\approvisionnements.csv"),[Delimiter=";", Columns=11, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    #"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    #"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers",{{"appro_id", type text}, {"date", type date}, {"restaurant_id", type text}, {"fournisseur_id", type text}, {"date_commande", type date}, {"date_prevue", type date}, {"date_reception", type date}, {"montant_ht", type number}, {"retard_jours", Int64.Type}, {"a_heure", Int64.Type}, {"statut", type text}})
in
    #"Changed Type"

// transporteurs
let
    Source = Csv.Document(File.Contents(pDossier & "\Sources\transporteurs.csv"),[Delimiter=";", Columns=2, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    #"Changed Type" = Table.TransformColumnTypes(Source,{{"Column1", type text}, {"Column2", type text}}),
    #"Promoted Headers" = Table.PromoteHeaders(#"Changed Type", [PromoteAllScalars=true]),
    #"Changed Type1" = Table.TransformColumnTypes(#"Promoted Headers",{{"transporteur_id", type text}, {"transporteur", type text}})
in
    #"Changed Type1"

// livraisons
let
    Source = Csv.Document(File.Contents(pDossier & "\Sources\livraisons.csv"),[Delimiter=";", Columns=13, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    #"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    #"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers",{{"livraison_id", type text}, {"commande_id", type text}, {"date", type date}, {"restaurant_id", type text}, {"client_id", type text}, {"transporteur_id", type text}, {"preparation_min", type number}, {"attente_min", type number}, {"transport_min", type number}, {"delai_total_min", type number}, {"promesse_min", Int64.Type}, {"a_heure", Int64.Type}, {"statut", type text}})
in
    #"Changed Type"

// clients
let
    Source = Csv.Document(File.Contents(pDossier & "\Sources\clients.csv"),[Delimiter=";", Columns=3, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    #"Changed Type" = Table.TransformColumnTypes(Source,{{"Column1", type text}, {"Column2", type text}, {"Column3", type text}}),
    #"Promoted Headers" = Table.PromoteHeaders(#"Changed Type", [PromoteAllScalars=true]),
    #"Changed Type1" = Table.TransformColumnTypes(#"Promoted Headers",{{"client_id", type text}, {"programme_fidelite", type text}, {"accord_enquete", type text}})
in
    #"Changed Type1"

// invitations
let
    Source = Csv.Document(File.Contents(pDossier & "\Sources\invitations.csv"),[Delimiter=";", Columns=5, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    #"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    #"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers",{{"invitation_id", type text}, {"commande_id", type text}, {"date", type date}, {"restaurant_id", type text}, {"client_id", type text}})
in
    #"Changed Type"

// avis
let
    Source = Csv.Document(File.Contents(pDossier & "\Sources\avis.csv"),[Delimiter=";", Columns=8, Encoding=65001, QuoteStyle=QuoteStyle.None]),
    #"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    #"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers",{{"avis_id", type text}, {"invitation_id", type text}, {"commande_id", type text}, {"date", type date}, {"restaurant_id", type text}, {"client_id", type text}, {"note", Int64.Type}, {"motif", type text}})
in
    #"Changed Type"

// previsions
let
    Source = Csv.Document(File.Contents(pDossier & "\Resultats\previsions.csv"), [Delimiter=";", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Entetes = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Types = Table.TransformColumnTypes(Entetes, {{"date", type date}, {"restaurant_id", type text}, {"restaurant", type text}, {"origine", type date}, {"groupe", type text}, {"reel", type number}, {"prevision", type number}, {"reference", type number}, {"ecart_abs", type number}, {"erreur_ref", type number}, {"arbres", type number}, {"meme_jour", type number}, {"modele", type text}}, "en-US")
in
    Types

// risques
let
    Source = Csv.Document(File.Contents(pDossier & "\Resultats\risques.csv"), [Delimiter=";", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Entetes = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Types = Table.TransformColumnTypes(Entetes, {{"date", type date}, {"restaurant_id", type text}, {"restaurant", type text}, {"canal", type text}, {"risque", type number}}, "en-US")
in
    Types

