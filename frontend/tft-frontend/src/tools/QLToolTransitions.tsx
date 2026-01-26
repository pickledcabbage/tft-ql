/**
 * QLToolTransitions - Displays team compositions based on selected champions, levels, and minimum games.
 * Shows what champions need to be added to complete compositions.
 * WRITTEN BY CLAUDE
 */
import {
    Autocomplete,
    Box,
    Button,
    Card,
    Table,
    TableBody,
    TableCell,
    TableContainer,
    TableHead,
    TableRow,
    TableSortLabel,
    TextField,
    CircularProgress,
    Typography
} from "@mui/material";
import React, { useEffect, useState, useCallback, useRef } from "react";
import { ENDPOINT } from "../Config";
import axios from "axios";
import { SessionData } from "../SessionData";

/**
 * Champion type from /set_info endpoint.
 * WRITTEN BY CLAUDE
 */
interface Champion {
    apiName: string;
    name: string;
    cost: number;
    traits: string[];
}

/**
 * Trait type from /set_info endpoint.
 * WRITTEN BY CLAUDE
 */
interface Trait {
    apiName: string;
    name: string;
}

/**
 * Composition data from /transitions endpoint.
 * WRITTEN BY CLAUDE
 */
interface Composition {
    cluster: string;
    units: string[];
    games: number;
    avg_place: number;
    level: number;
    traits: [string, number][];
}

/**
 * Level option for the level selector.
 * WRITTEN BY CLAUDE
 */
interface LevelOption {
    value: number;
    label: string;
}

type SortField = 'avg_place' | 'games';
type SortDirection = 'asc' | 'desc';

/**
 * Props for QLToolTransitions component.
 * WRITTEN BY CLAUDE
 */
interface Props {
    sessionData: SessionData;
    cachedState: any;
    cacheState: (state: any) => void;
    isFocused: boolean;
}

const styles = {
    container: {
        display: 'flex',
        flexDirection: 'column' as const,
        height: '100%',
        padding: '8px',
        gap: '8px'
    },
    searchBar: {
        display: 'flex',
        gap: '8px',
        alignItems: 'center',
        flexWrap: 'wrap' as const
    },
    tableContainer: {
        flexGrow: 1,
        overflow: 'auto'
    },
    champCell: {
        fontSize: '12px'
    },
    traitsCell: {
        fontSize: '11px',
        maxWidth: '150px'
    }
};

/**
 * Available levels for selection (4-10).
 * WRITTEN BY CLAUDE
 */
const LEVEL_OPTIONS: LevelOption[] = [
    { value: 4, label: 'Level 4' },
    { value: 5, label: 'Level 5' },
    { value: 6, label: 'Level 6' },
    { value: 7, label: 'Level 7' },
    { value: 8, label: 'Level 8' },
    { value: 9, label: 'Level 9' },
    { value: 10, label: 'Level 10' },
];

/**
 * QLToolTransitions component for displaying team compositions based on selected champions.
 * WRITTEN BY CLAUDE
 *
 * @param props - Component props containing sessionData and focus state
 * @returns React component
 */
export default function QLToolTransitions(props: Props) {
    const [champions, setChampions] = useState<Champion[]>([]);
    const [traits, setTraits] = useState<Trait[]>([]);
    const [selectedChamps, setSelectedChamps] = useState<Champion[]>([]);
    const [selectedLevels, setSelectedLevels] = useState<LevelOption[]>([LEVEL_OPTIONS[4]]); // Default to level 8
    const [minGames, setMinGames] = useState<number>(100);
    const [comps, setComps] = useState<Composition[]>([]);
    const [loading, setLoading] = useState<boolean>(false);
    const [error, setError] = useState<string>('');
    const [sortField, setSortField] = useState<SortField>('avg_place');
    const [sortDirection, setSortDirection] = useState<SortDirection>('asc');
    const inputRef = useRef<HTMLInputElement>(null);

    // Fetch champions and traits on mount
    useEffect(() => {
        axios.get(ENDPOINT + '/set_info')
            .then(res => {
                const champs: Champion[] = res.data.champs || [];
                // Sort by cost then name for display
                champs.sort((a, b) => a.cost - b.cost || a.name.localeCompare(b.name));
                setChampions(champs);
                setTraits(res.data.traits || []);
            })
            .catch(e => setError('Error fetching champions: ' + e));
    }, []);

    /**
     * Fetches compositions based on selected champions, levels, and minimum games.
     * WRITTEN BY CLAUDE
     */
    const fetchComps = useCallback(() => {
        setLoading(true);
        setError('');

        const champIds = selectedChamps.map(c => c.apiName).join(',');
        const levels = selectedLevels.map(l => l.value).join(',');

        let url = `${ENDPOINT}/transitions?min_games=${minGames}`;
        if (champIds) {
            url += `&champ_ids=${encodeURIComponent(champIds)}`;
        }
        if (levels) {
            url += `&levels=${encodeURIComponent(levels)}`;
        }

        axios.get(url)
            .then(res => {
                setComps(res.data.comps || []);
            })
            .catch(e => setError('Error fetching compositions: ' + e))
            .finally(() => setLoading(false));
    }, [selectedChamps, selectedLevels, minGames]);

    // Handle CTRL+Enter keyboard shortcut
    useEffect(() => {
        const handleKeyDown = (event: KeyboardEvent) => {
            if (event.ctrlKey && event.key === 'Enter' && props.isFocused) {
                fetchComps();
            }
        };
        document.addEventListener('keydown', handleKeyDown);
        return () => document.removeEventListener('keydown', handleKeyDown);
    }, [fetchComps, props.isFocused]);

    /**
     * Handle CTRL+W keyboard shortcut to focus search bar.
     * WRITTEN BY CLAUDE
     */
    useEffect(() => {
        if (!props.isFocused) {
            return;
        }
        const handleKeyDown = (event: KeyboardEvent) => {
            if (event.ctrlKey && event.key === 'w') {
                event.preventDefault();
                inputRef.current?.focus();
            }
        };
        document.addEventListener('keydown', handleKeyDown);
        return () => document.removeEventListener('keydown', handleKeyDown);
    }, [props.isFocused]);

    /**
     * Handles sort column click.
     * WRITTEN BY CLAUDE
     */
    const handleSort = (field: SortField) => {
        if (sortField === field) {
            setSortDirection(prev => prev === 'asc' ? 'desc' : 'asc');
        } else {
            setSortField(field);
            setSortDirection(field === 'avg_place' ? 'asc' : 'desc');
        }
    };

    /**
     * Sorts compositions by current sort field and direction.
     * WRITTEN BY CLAUDE
     */
    const sortedComps = [...comps].sort((a, b) => {
        const multiplier = sortDirection === 'asc' ? 1 : -1;
        return (a[sortField] - b[sortField]) * multiplier;
    });

    /**
     * Formats champions to add (composition units minus selected champions).
     * Champions are sorted by cost.
     * WRITTEN BY CLAUDE
     */
    const formatChampsToAdd = (comp: Composition): string => {
        const units = comp.units || [];
        const selectedApiNames = new Set(selectedChamps.map(c => c.apiName));

        // Filter out selected champions
        const champsToAdd = units.filter(unit => !selectedApiNames.has(unit));

        // Create a map from apiName to champion data for cost lookup
        const champMap = new Map(champions.map(c => [c.apiName, c]));

        // Sort units by cost
        const sortedUnits = [...champsToAdd].sort((a, b) => {
            const costA = champMap.get(a)?.cost || 99;
            const costB = champMap.get(b)?.cost || 99;
            return costA - costB;
        });

        return sortedUnits.map(unit => {
            const champData = champMap.get(unit);
            return champData?.name || unit.replace(/^TFT\d+_/, '');
        }).join(', ');
    };

    /**
     * Formats traits with their active levels.
     * WRITTEN BY CLAUDE
     */
    const formatTraits = (comp: Composition): React.ReactNode => {
        const compTraits = comp.traits || [];
        const traitElements: React.ReactNode[] = [];

        for (let i = 0; i < compTraits.length; i++) {
            const [traitApiId, level] = compTraits[i];
            const traitData = traits.find(t => t.apiName === traitApiId);
            const traitName = traitData?.name || traitApiId.replace(/^TFT\d+_/, '');
            traitElements.push(<div key={traitApiId}>{traitName} ({level})</div>);
        }

        return <>{traitElements}</>;
    };

    /**
     * Handles minGames input change, ensuring it's a valid positive integer.
     * WRITTEN BY CLAUDE
     */
    const handleMinGamesChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        const value = parseInt(e.target.value, 10);
        if (!isNaN(value) && value >= 0) {
            setMinGames(value);
        } else if (e.target.value === '') {
            setMinGames(0);
        }
    };

    return (
        <Card sx={{ height: '100%' }}>
            <Box sx={styles.container}>
                <Box sx={styles.searchBar}>
                    <Autocomplete
                        multiple
                        options={champions}
                        value={selectedChamps}
                        onChange={(_e, newValue) => setSelectedChamps(newValue)}
                        getOptionLabel={(option) => `${option.name} (${option.cost})`}
                        isOptionEqualToValue={(option, value) => option.apiName === value.apiName}
                        sx={{ flexGrow: 1, minWidth: 200 }}
                        size="small"
                        renderInput={(params) => (
                            <TextField
                                {...params}
                                inputRef={inputRef}
                                label="Select Champions"
                                placeholder="Type to search (CTRL + W to focus)..."
                            />
                        )}
                    />
                    <Autocomplete
                        multiple
                        options={LEVEL_OPTIONS}
                        value={selectedLevels}
                        onChange={(_e, newValue) => setSelectedLevels(newValue)}
                        getOptionLabel={(option) => option.label}
                        isOptionEqualToValue={(option, value) => option.value === value.value}
                        sx={{ minWidth: 180 }}
                        size="small"
                        renderInput={(params) => (
                            <TextField
                                {...params}
                                label="Levels"
                                placeholder="Select levels..."
                            />
                        )}
                    />
                    <TextField
                        type="number"
                        label="Min Games"
                        value={minGames}
                        onChange={handleMinGamesChange}
                        size="small"
                        sx={{ width: 100 }}
                        inputProps={{ min: 0 }}
                    />
                    <Button
                        variant="contained"
                        onClick={fetchComps}
                        disabled={loading}
                    >
                        {loading ? <CircularProgress size={20} /> : 'Search'}
                    </Button>
                </Box>

                {error && (
                    <Typography color="error" variant="body2">{error}</Typography>
                )}

                <TableContainer sx={styles.tableContainer}>
                    <Table size="small" stickyHeader>
                        <TableHead>
                            <TableRow>
                                <TableCell>Champions to Add</TableCell>
                                <TableCell>Traits</TableCell>
                                <TableCell sortDirection={sortField === 'avg_place' ? sortDirection : false}>
                                    <TableSortLabel
                                        active={sortField === 'avg_place'}
                                        direction={sortField === 'avg_place' ? sortDirection : 'asc'}
                                        onClick={() => handleSort('avg_place')}
                                    >
                                        Avg Place
                                    </TableSortLabel>
                                </TableCell>
                                <TableCell sortDirection={sortField === 'games' ? sortDirection : false}>
                                    <TableSortLabel
                                        active={sortField === 'games'}
                                        direction={sortField === 'games' ? sortDirection : 'desc'}
                                        onClick={() => handleSort('games')}
                                    >
                                        Games
                                    </TableSortLabel>
                                </TableCell>
                            </TableRow>
                        </TableHead>
                        <TableBody>
                            {sortedComps.map((comp, index) => (
                                <TableRow key={comp.cluster + '-' + comp.level + '-' + index} hover>
                                    <TableCell sx={styles.champCell}>{formatChampsToAdd(comp)}</TableCell>
                                    <TableCell sx={styles.traitsCell}>{formatTraits(comp)}</TableCell>
                                    <TableCell>{comp.avg_place.toFixed(2)}</TableCell>
                                    <TableCell>{comp.games.toLocaleString()}</TableCell>
                                </TableRow>
                            ))}
                            {sortedComps.length === 0 && !loading && (
                                <TableRow>
                                    <TableCell colSpan={4} align="center">
                                        <Typography variant="body2" color="textSecondary">
                                            No compositions found. Press CTRL + Enter to search.
                                        </Typography>
                                    </TableCell>
                                </TableRow>
                            )}
                        </TableBody>
                    </Table>
                </TableContainer>
            </Box>
        </Card>
    );
}
